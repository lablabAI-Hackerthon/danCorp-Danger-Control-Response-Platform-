# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the simulated home.
    *   `perception_node` (Camera/Lidar data collection): Gathers visual and spatial data and publishes to topics.
    *   `reasoning_node` (The Gemini Agent - Brain): Receives images, sends them to Gemini 1.5 Flash to evaluate threats semantically, and returns structured JSON commands.
    *   `action_controller` (Interface to simulated actuators): Executes physical containment actions like locking doors, cutting power, or deploying hydro spray.
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends alerts to authorities (Police, Fire Dept) or the Homeowner based on the confirmed threat.

## 2. The Logic & Behavior Tree

*   Outline a Behavior Tree (using `py_trees`) that manages the state: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.
    *   **Root (Selector)**: Prioritizes the Emergency Sequence over the Patrol Sequence.
    *   **Emergency Sequence (Sequence)**:
        *   `CheckAnomaly` (Condition): Checks `sensor_trigger` on the blackboard.
        *   `Consult_Gemini` (Action): The leaf node described below.
        *   `Execute_Containment` (Action): Triggers simulated actuators and external API alerts if a threat is confirmed.
    *   **Patrol Sequence (Sequence)**: Manages standard `Patrol` logic.
    *   **Idle**: Default state when no other actions are active.

*   **How the "Consult_Gemini" leaf works:**
    When `CheckAnomaly` succeeds, the `Consult_Gemini` leaf takes over. It pauses the robot's movement (setting velocity to zero) to stabilize the camera. It captures a snapshot from the `/camera/image_raw` topic, and then formats it into a prompt sent to the Gemini 1.5 Flash API. Crucially, the system prompt enforces a JSON-only response. The leaf waits up to 10 seconds for the API response, parses the JSON decision (extracting `threat_detected`, `type`, `action`, and `confidence`), and updates the blackboard keys so `Execute_Containment` can decide what physical actions to take.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
import cv2
import json
import os
import google.generativeai as genai
from PIL import Image as PILImage

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')
        self.declare_parameter('google_api_key', os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY"))
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value

        self.subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()
        self.last_process_time = self.get_clock().now()
        self.min_process_interval = 1.0  # 1.0 Hz rate limit

        if api_key == "YOUR_API_KEY" or not api_key:
            self.get_logger().error("Missing GOOGLE_API_KEY parameter.")
            self.model = None
            return

        try:
            genai.configure(api_key=api_key)
            system_instruction = (
                "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )
            self.model = genai.GenerativeModel(
                'gemini-1.5-flash',
                system_instruction=system_instruction,
                generation_config={"response_mime_type": "application/json"}
            )
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().error(f'Gemini configuration failed: {e}')
            self.model = None

    def image_callback(self, msg):
        if not self.model:
            return

        current_time = self.get_clock().now()
        dt_seconds = (current_time.nanoseconds - self.last_process_time.nanoseconds) / 1e9
        if dt_seconds < self.min_process_interval:
            return

        self.last_process_time = current_time

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.model.generate_content([pil_img])

            # Since response_mime_type is JSON, response.text is already a raw JSON string
            text_response = response.text.strip()
            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            data = json.loads(text_response)
            if data.get('threat_detected'):
                self.get_logger().warn(f"THREAT DETECTED: {data['type']} (Confidence: {data['confidence']})")
                action_msg = String()
                action_msg.data = json.dumps(data)
                self.publisher_.publish(action_msg)

        except json.JSONDecodeError as e:
            self.get_logger().error(f'Failed to decode Gemini response JSON: {e}')
        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

def main(args=None):
    rclpy.init(args=args)
    node = ReasoningAgent()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
```

## 4. The Simulation Environment Strategy

*   **Setting up the Gazebo World (`house.sdf`)**: We use Gazebo Fortress with a simulated home environment (`house.sdf`). The world features a `security_robot` model modeled as a differential-drive chassis equipped with a camera sensor and generic environmental sensors.
*   **Visualizing Actions for the Demo**: To demonstrate the Action phase visually, we use Gazebo visual plugins and effects:
    *   **Fire/Hydro Spray**: A particle emitter plugin is attached to the robot. Upon triggering "Hydro Spray," the emitter activates, shooting blue particles representing water at the "Uncontrolled Fire."
    *   **Intruder/Locking Doors**: Doors are individual models. We implement a visual plugin to change a door model's color to bright red when "Locked" is triggered, signaling containment.
    *   **Gas Leak**: A green, translucent cloud represents a gas leak. When "Close Valve" is executed, the cloud model's scale is reduced to zero or hidden.
    *   **Electrical Fault**: Simulated sparks on a wall model cease when the "Cut Power" command triggers the breaker simulation.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
