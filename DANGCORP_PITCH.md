# Dangcorp (Danger Control & Response Platform)

As the Senior Robotics Solutions Architect and CTO, I am thrilled to present our "Simulation-First" MVP for Dangcorp. This document outlines our approach to building an autonomous home safety robot that leverages ROS 2, Gazebo Simulation, and Google Gemini 1.5 Flash for high-level reasoning. Our goal is to demonstrate "Semantic Security"—understanding the context of a situation rather than relying on simple motion triggers.

The mission is simple: The robot patrols a simulated home. Upon detecting anomalies, it consults Gemini for advanced analysis. If a threat is confirmed, the robot executes physical containment in simulation and alerts authorities via API.

---

### 1. The Architecture & Tech Stack

Our platform is built on a robust, modern robotics stack:

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble. This provides a stable, modern framework for inter-process communication.
* **Simulation:** Gazebo Fortress (Ignition) for physics. We use this to simulate realistic interactions, such as water spraying for fire control and gas clouds for leak scenarios.
* **Reasoning Engine:** Google Gemini 1.5 Flash API. Chosen for its speed and ability to output structured JSON, this acts as the semantic brain of the system.
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Manages autonomous patrol, dynamic obstacle avoidance, and path planning throughout the simulated home.
  * `perception_node` (Camera/Lidar data collection): Aggregates sensor data from the robot and publishes it to ROS topics.
  * `reasoning_node` (The Gemini Agent - Brain): Subscribes to visual data, interfaces with the Gemini API to analyze context, and makes high-level decisions.
  * `action_controller` (Interface to simulated actuators): Receives JSON commands from the reasoning node and executes physical containment strategies (e.g., locking doors, triggering hydro spray).
  * `cloud_reporter` (Handles Twilio/External API calls): Bridges the ROS network to external services, sending alerts to authorities or the homeowner.

### 2. The Logic & Behavior Tree

We manage the complex state of the robot using a Behavior Tree (implemented via `py_trees`), allowing for clear, reactive, and easily extensible logic.

**State Flow:**
`Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`

**How the "Consult_Gemini" Leaf Works:**
When the system suspects an anomaly (e.g., via a basic sensor threshold spike), the `Consult_Gemini` leaf is triggered. Its execution follows these steps:
1. **Pause:** It temporarily halts the robot's navigation (`Patrol`) to ensure a stable image.
2. **Capture:** It grabs the latest image from the `/camera/image_raw` topic.
3. **Send:** It sends the captured image alongside a specific system prompt to the Gemini 1.5 Flash LLM.
4. **Parse & Decide:** It waits for the LLM's response, parses the returned JSON string, and updates the Behavior Tree's blackboard, which then triggers the `Execute_Containment` node if a threat is confirmed.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

Below is the complete Python code for our ROS 2 node, `reasoning_agent.py`. It integrates our visual feed with Gemini 1.5 Flash to achieve semantic security.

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

# Fallback for API Key configuration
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

            # Prepare image for Gemini (convert BGR to RGB)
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

### 4. The Simulation Environment Strategy

To validate our logic safely and repeatedly, we employ a Gazebo-based simulation approach.

**Gazebo World (`house.sdf`):**
We start with a standard residential layout (like an AWS Robomaker Small House) and inject procedural anomalies. The robot is equipped with a simulated RGB camera, LiDAR, and virtual sensors mapped to proximity zones for things like gas leaks.

**Visualizing the "Action" Phase:**
For our MVP demo, physical containment is visualized directly within the simulation:
*   **Fire/Hydro Spray:** We attach a particle emitter plugin to the robot. Upon receiving a "spray" command, the action controller enables the emitter, generating a visual water stream aimed at the fire source.
*   **Intruder/Locking Doors:** When a "lock" command is executed, a script manipulates the door model's visual properties (changing the frame color to Red) and locks its joint velocity limit to 0, visually and physically securing the room.
*   **Gas Leak/Close Valve:** A simulated green particulate cloud represents the leak. Triggering the "close valve" action scales this cloud model down to zero over a few seconds, indicating successful containment.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—dumb motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire, or a family member from an armed intruder. Our **Simulation-First** approach allows us to train, iterate, and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This means we can deploy a battle-tested, AI-driven guardian that avoids false positives entirely, scales infinitely, and provides a level of intelligent response fundamentally absent from the market today.
