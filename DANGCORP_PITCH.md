# Dangcorp (Danger Control & Response Platform)

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Responsible for autonomous navigation, path planning, and obstacle avoidance within the simulated home environment.
  * `perception_node` (Camera/Lidar data collection): Handles the aggregation of raw sensor data (RGB images, depth, LiDAR scans) from the Gazebo simulation and publishes them to ROS 2 topics.
  * `reasoning_node` (The Gemini Agent - Brain): The core intelligence unit. It subscribes to sensor streams and, upon detecting an anomaly, queries the Gemini API for semantic understanding and threat validation.
  * `action_controller` (Interface to simulated actuators): Translates high-level decisions (e.g., "lock doors") into physical simulated actions (e.g., altering model joint velocities or changing colors).
  * `cloud_reporter` (Handles Twilio/External API calls): Manages external communications, sending structured API alerts to authorities or homeowners based on the confirmed threat.

## 2. The Logic & Behavior Tree

The robot's decision-making process is governed by a Behavior Tree implemented using `py_trees`. The state transitions follow a priority-based selector:

* **State Flow:** `Idle` → `Patrol` → `anomaly_detected` → `Consult_Gemini` → `Execute_Containment`

**How the `Consult_Gemini` Leaf Works:**
The `Consult_Gemini` leaf acts as the critical decision gate. When a lower-level sensor (like a motion detector or a basic OpenCV threshold) flags a potential issue, the tree transitions to this leaf, which executes the following sequence:
1. **Pause:** It immediately halts the robot's movement to ensure a stable frame and prevent entering a potentially dangerous area.
2. **Capture:** It grabs the latest frame from the `/camera/image_raw` topic.
3. **Send:** It sends the captured image alongside a strict system prompt to the Google Gemini 1.5 Flash API.
4. **Parse:** It receives and parses the structured JSON response from Gemini, updating the Behavior Tree's blackboard with the decision (e.g., whether to proceed to `Execute_Containment` or return to `Patrol` if it was a false alarm).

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

# Placeholder for API Key configuration
API_KEY = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")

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
        self.model = None
        try:
            genai.configure(api_key=API_KEY)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def image_callback(self, msg):
        if not self.model:
            return

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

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

            # Clean up response to ensure it's valid JSON
            text_response = text_response.replace('```json', '').replace('```', '').strip()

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

**World Setup (`house.sdf`):**
The Gazebo environment will utilize a detailed `house.sdf` world containing typical household elements (furniture, doors, appliances). The `security_robot` (a differential drive platform with a camera and sensors) will be spawned into this world. We will strategically place specific "threat models" around the house, such as a localized fire graphic or an intruder model, to test the robot's detection capabilities.

**Visualizing Actions for the Demo:**
To effectively demonstrate the robot's responses without physical hardware, we use dynamic simulation features:
*   **Hydro Spray (Fire):** When a fire is detected and the `spray` command is issued, the `action_controller` will trigger a Gazebo particle emitter attached to the robot, simulating a stream of water aimed at the fire model.
*   **Locking Doors (Intruder):** Upon confirming an intruder, the `lock` command will cause the simulation to dynamically alter the material properties of the door models, turning them bright red to visually indicate a "locked" state, while simultaneously setting their joint velocity limits to zero.
*   **Gas Leak / Power Cut:** We can use simple visual cues, such as changing a glowing green "gas cloud" model's transparency to 0 (closing the valve), or switching off the simulated lighting in a specific room (cutting power).

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security is fundamentally broken; it suffers from the "Cat Problem"—dumb motion sensors that trigger on pets and shadows, leading to massive alarm fatigue and ignored threats. Dangcorp fixes this by introducing **Semantic Security**. By integrating the lightning-fast Google Gemini 1.5 Flash API as our reasoning engine, our robots don't just "see" motion; they *understand* the context, instantly distinguishing a harmless flickering candle from a devastating house fire. And because we are building **Simulation-First**, we can rapidly iterate, train, and validate these complex decision-making models across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This approach allows us to scale a battle-tested, AI-driven guardian infinitely faster and cheaper than legacy hardware companies, bringing enterprise-grade safety to the consumer home.