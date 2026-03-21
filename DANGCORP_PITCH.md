### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated environment.
  * `perception_node` (Camera/Lidar data collection): Gathers and publishes visual and spatial data from the robot's simulated sensors.
  * `reasoning_node` (The Gemini Agent - Brain): Receives sensor data, constructs prompts, and calls the Gemini API to analyze context and identify threats.
  * `action_controller` (Interface to simulated actuators): Listens for commands from the reasoning node and triggers physical responses in simulation (e.g., locking doors, deploying hydro spray).
  * `cloud_reporter` (Handles Twilio/External API calls): Connects to external services to send alerts (SMS, push notifications) to owners or emergency services.

### 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to robustly manage the robot's state and priorities.

**Tree Structure:**
* **Root** (Selector) - Prioritizes emergency response over regular patrols.
  * **Emergency Sequence** (Sequence) - Triggered when a potential issue arises.
    * `anomaly_detected` (Condition): Checks if basic sensors (motion, sudden noise) have tripped.
    * `Consult_Gemini` (Action): Verifies the anomaly using the LLM.
    * `Execute_Containment` (Action): Triggers if Gemini confirms a threat.
  * **Patrol Sequence** (Sequence) - Normal operation.
    * `Patrol` (Action): Navigates through predefined waypoints in the house.
  * **Idle** (Action) - Fallback state.

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected, the `Consult_Gemini` leaf executes. It immediately halts the robot to stabilize the camera. It captures a high-resolution snapshot from the `/camera/image_raw` topic and transmits this image alongside a rigid system prompt to the Google Gemini 1.5 Flash API. Once the API returns a response, the leaf parses the JSON to extract the decision (`threat_detected`, `type`, `action`). It updates the blackboard with this data, which the subsequent `Execute_Containment` node reads to determine the appropriate physical response.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

Below is the implementation of our `reasoning_agent.py` ROS 2 node.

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
# In a real scenario, this would be a parameter or env var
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

Our testing and demonstration environment is built in Gazebo Fortress, using a custom world definition (`house.sdf`). The world features a fully furnished home layout designed to test navigation and line-of-sight perception.

**Setup & Sensors:**
The robot model is equipped with a differential drive plugin, a 2D LiDAR for Nav2 mapping, and an RGB camera sensor pointed forward. We use `ros_gz_bridge` to expose the Gazebo camera feed to the `/camera/image_raw` ROS topic. We inject "threats" dynamically into the simulation, such as spawning an intruder model, a flickering fire visual, or a visual representation of a gas cloud.

**Visualizing Actions:**
To clearly demonstrate the robot's response during the MVP pitch, we use visual indicators in Gazebo:
*   **Hydro Spray (Fire):** We attach a particle emitter plugin to the robot. When the `action_controller` receives a "spray" command, it publishes a message that activates the emitter, creating a visible water stream effect targeting the fire.
*   **Locking Doors:** Doors in the simulation are configured with color-changing plugins. When the "lock" command is issued, the door frame's material color instantly changes to solid **Red**, and the joint velocity limit is forced to zero to prevent movement.
*   **Gas Leak Control:** The gas cloud is a visual model. Closing the valve triggers a script that gradually scales the gas cloud model down to zero, simulating dissipation.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—dumb motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless flickering candle from a raging house fire, or a family member from an armed intruder. Furthermore, our **Simulation-First** approach is our secret weapon for rapid iteration. By testing complex AI decision-making loops across millions of procedurally generated home scenarios in Gazebo, we validate the logic *before* manufacturing a single piece of hardware. This means we can deploy a battle-tested, zero-false-positive guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
