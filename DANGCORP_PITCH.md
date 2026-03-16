### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:** Define the responsibilities for:
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the home.
  * `perception_node` (Camera/Lidar data collection): Collects and publishes visual data from the robot's simulated RGB camera and LiDAR to ROS 2 topics.
  * `reasoning_node` (The Gemini Agent - Brain): The core logic unit that interfaces with the Gemini 1.5 Flash API to process images and output semantic decisions.
  * `action_controller` (Interface to simulated actuators): Receives commands to execute physical actions like locking doors, spraying water, or closing valves in the simulated environment.
  * `cloud_reporter` (Handles Twilio/External API calls): Sends alerts with parsed JSON data to authorities or the owner (e.g., Fire Dept, Police).

### 2. The Logic & Behavior Tree

* **Behavior Tree Outline:**
  Using `py_trees`, we maintain a structured fallback and sequence model:
  * **Root (Selector)**
    * **Emergency Sequence**
      * `anomaly_detected` (Condition: Motion, Sensor Spike)
      * `Consult_Gemini` (Action: Send image to LLM)
      * `Execute_Containment` (Action: Execute parsed JSON action)
    * **Patrol Sequence**
      * `Patrol` (Action: Navigate waypoints)
    * **Idle** (Action: Wait for instructions)

* **The "Consult_Gemini" Leaf:**
  When an anomaly triggers this leaf, the behavior tree temporarily pauses the robot's movement. It captures an image from `/camera/image_raw`. This image, along with our specific system prompt, is sent to the Gemini API. The robot waits for a JSON response containing `threat_detected`, `type`, `action`, and `confidence`. Once received, the JSON is parsed and used to decide whether to proceed to `Execute_Containment`.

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
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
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

            # Clean up response to ensure it's valid JSON (remove markdown code blocks if any)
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

### 4. The Simulation Environment Strategy

**Gazebo World setup (`house.sdf`):**
* The simulation leverages Gazebo Fortress with an environment mimicking a home, containing doors, specific hazard models (like a green gas cloud for gas leaks), and smart home nodes (like a smart breaker for an electrical fault).

**Visualizing the "Action" phase:**
* **Hydro Spray:** When the `spray` command is published, a Gazebo visual plugin activates a particle emitter representing water spray on the robot's effector.
* **Lock Doors:** When the `lock` action executes, the visual plugin changes the color of the door models to **Red** to signify they are locked, and it zeros out their joint velocity limits to physically prevent entry in the simulation.
* **Close Valve:** Gas leak simulations feature a localized visual gas cloud. On `close valve`, this model is hidden or scaled down to simulate containment.

### 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
