# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the home.
    *   `perception_node` (Camera/Lidar data collection): Gathers and publishes environmental data to the system.
    *   `reasoning_node` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini to evaluate threats.
    *   `action_controller` (Interface to simulated actuators): Executes physical actions like locking doors, spraying water, cutting power, or closing valves.
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends alerts to external authorities (Fire Dept., Police) or the home owner.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state:

**Tree Structure:**
*   **Idle**
*   **Patrol**
*   **anomaly_detected**
*   **Consult_Gemini**
*   **Execute_Containment**

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected (e.g., motion detected, sensor threshold crossed), the "Consult_Gemini" leaf triggers. This leaf will pause the robot's movement. It then captures a snapshot from the camera, sends the image to the Google Gemini 1.5 Flash API with a specific system prompt, and waits for the evaluation. Once the response is received, it parses the JSON decision to update the blackboard, allowing the behavior tree to decide whether to enter the "Execute_Containment" state.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String, Bool
from cv_bridge import CvBridge
import json
import os
import google.generativeai as genai
from PIL import Image as PILImage

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Enforce API key requirement securely
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY environment variable is not set!")
            raise ValueError("GOOGLE_API_KEY environment variable is required.")

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.trigger_subscription = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.is_triggered = False
        self.min_process_interval = 1.0 # 1.0 Hz
        self.last_process_time = self.get_clock().now()

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        if msg.data:
            self.is_triggered = True

    def image_callback(self, msg):
        if not self.is_triggered:
            return

        now = self.get_clock().now()
        time_diff = (now.nanoseconds - self.last_process_time.nanoseconds) / 1e9

        if time_diff < self.min_process_interval:
            return

        self.last_process_time = now
        self.is_triggered = False

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        try:
            # Convert ROS Image to OpenCV image with rgb8 encoding
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='rgb8')

            # Prepare image for Gemini (needs PIL or bytes)
            pil_img = PILImage.fromarray(cv_image)

            # Consult Gemini
            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            response = self.model.generate_content([system_prompt, image])
            text_response = response.text

            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            return json.loads(text_response)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data['type']} (Confidence: {data['confidence']})")

            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
            self.get_logger().info(f"Published Action: {data['action']}")
        else:
            self.get_logger().info("No threat detected.")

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

## 4. The Simulation Environment Strategy

**Gazebo World (`house.sdf`):**
We utilize Gazebo Fortress to host `house.sdf`, a standard home environment world modified specifically to test out Dangcorp scenarios. This allows the robot to seamlessly deploy simulated RGB cameras, LiDARs, and a "gas sensor" capable of measuring the proximity to gas leak source models.

**Visualizing Actions:**
To ensure a vivid demonstration of the platform's capabilities without real-world risk, simulated actions provide clear visual feedback:
*   **Hydro Spray (Fire):** Simulated using a particle emitter attached to the robot. Emitting a water spray effect when activated.
*   **Locking Doors (Intruder):** Implemented via visual plugins that color door models **Red** while setting the joint limit to zero, physically and visually locking them.
*   **Cut Power (Electrical):** Turning off light sources and triggering an emergency red lighting scheme in the simulation.
*   **Close Valve (Gas):** Fading out the green cloud particle model acting as a gas leak.

## 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
