### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:** Define the responsibilities for:
    * `navigation_node` (Nav2 stack): Handles autonomous patrol, waypoints, and path planning.
    * `perception_node` (Camera/Lidar data collection): Processes raw data from Gazebo sensors and publishes them to ROS 2 topics.
    * `reasoning_node` (The Gemini Agent - Brain): Receives visual and sensor data, prompts the Gemini 1.5 Flash API for anomaly assessment, and decides on required actions.
    * `action_controller` (Interface to simulated actuators): Receives JSON commands from the reasoning node and triggers physical responses in simulation (e.g., spraying water, locking doors).
    * `cloud_reporter` (Handles Twilio/External API calls): Transmits alerts to external parties (owners, fire department, police) when critical scenarios are confirmed.

### 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

*   **Root Selector**: Decides whether to handle an emergency, patrol, or idle.
    *   **Emergency Sequence**:
        *   `anomaly_detected` (Condition): Checks if basic threshold sensors or visual motion detectors are triggered.
        *   `Consult_Gemini` (Action): The core logic leaf. When triggered, it stops the robot's movement to ensure a clear image capture. It reads the latest image from `/camera/image_raw`, sends it to the Gemini LLM with our specific system prompt, and parses the returned JSON decision. It updates the blackboard with the threat status.
        *   `Execute_Containment` (Action): Reads the blackboard state and triggers the `action_controller` and `cloud_reporter` if a threat was confirmed.
    *   **Patrol Sequence**: Navigates between waypoints.
    *   **Idle**: Safe fallback state.

**How "Consult_Gemini" works:**
When the anomaly condition is met, this leaf pauses the robot. It captures an image, constructs a prompt context, and sends it to the Gemini 1.5 Flash API. It waits for the response, parses the JSON payload, and sets the Behavior Tree blackboard variable `threat_detected` (and its metadata) to allow the subsequent `Execute_Containment` node to act.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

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

# Ensure GOOGLE_API_KEY is available
API_KEY = os.environ.get("GOOGLE_API_KEY")
if not API_KEY:
    raise ValueError("GOOGLE_API_KEY environment variable is not set")

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Configure Gemini
        genai.configure(api_key=API_KEY)
        # Use native JSON mode via generation_config
        self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
        self.get_logger().info('Reasoning Agent Node Started. Gemini configured successfully.')

    def image_callback(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            self.get_logger().info('Consulting Gemini...')

            system_prompt = (
                "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )

            response = self.model.generate_content([system_prompt, pil_img])

            # Since response_mime_type is application/json, we can parse it directly
            decision = json.loads(response.text)

            if decision.get('threat_detected'):
                self.get_logger().warn(f"THREAT DETECTED: {decision['type']} (Confidence: {decision['confidence']})")
                action_msg = String()
                action_msg.data = json.dumps(decision)
                self.publisher_.publish(action_msg)
                self.get_logger().info(f"Published Action: {decision['action']}")
            else:
                self.get_logger().info("No threat detected.")

        except Exception as e:
            self.get_logger().error(f"Error processing image or API call: {str(e)}")

def main(args=None):
    rclpy.init(args=args)
    node = ReasoningAgent()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
```

### 4. The Simulation Environment Strategy

**Gazebo World Setup (`house.sdf`):**
We construct a standard home environment using pre-built indoor assets, representing an open-plan house. Key scenario locations are strategically placed: a kitchen stove (fire), a smart breaker box (electrical fault), a gas pipe (leak), and an entry door (intruder). The robot navigates this `house.sdf` world via Nav2 waypoints.

**Visualizing the "Action" Phase for the Demo:**
*   **Fire / Hydro Spray:** We implement a particle emitter attached to the robot's URDF. When the "Hydro Spray" action triggers, a ROS 2 command enables the emitter, spraying a directed burst of blue water particles.
*   **Intruder / Lock Doors:** The entry door models are equipped with custom visual plugins. Upon receiving the "Lock" command, the door frame's material color instantly shifts to Red, and its joint limits are rigidly locked.
*   **Gas Leak:** We utilize a visual green smoke particle effect or a transparent green sphere at the leak origin. Closing the valve visually scales this effect down to zero.
*   **Electrical Fault:** A small spark particle emitter near the breaker box is disabled when power is cut.

### 5. The "SURGE" Pitch Narrative

Traditional home security is fundamentally broken, plagued by the "Cat Problem"—dumb motion sensors that trigger on pets and shadows, causing alarm fatigue and ignored threats. **Dangcorp** introduces **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our autonomous robots don’t just "see" motion; they *understand* context, instantly distinguishing a harmless flickering candle from an uncontrolled house fire, or a family member from an armed intruder. Our **Simulation-First** approach is our unfair advantage: it allows us to battle-test these complex, AI-driven decision loops across millions of procedurally generated home scenarios in Gazebo *before* we manufacture a single piece of hardware. We are delivering a proven, infinitely scalable robotic guardian that solves the false positive crisis and scales safety without the hardware headache.
