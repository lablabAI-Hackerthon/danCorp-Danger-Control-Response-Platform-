### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
    * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated home.
    * `perception_node` (Camera/Lidar data collection): Gathers and publishes RGB visual data and sensor readings to topics like `/camera/image_raw`.
    * `reasoning_node` (The Gemini Agent - Brain): The core decision-making unit that subscribes to sensor data, interfaces with the Gemini API to analyze threats, and publishes actionable JSON commands.
    * `action_controller` (Interface to simulated actuators): Receives JSON commands and executes physical actions in simulation, such as activating hydro spray, locking doors, or closing valves.
    * `cloud_reporter` (Handles Twilio/External API calls): Listens for action commands and dispatches alerts to external parties (Fire Dept, Police, Owner) via API calls.


### 2. The Logic & Behavior Tree

* **Behavior Tree (py_trees) Outline:**
  * **Root** (Selector)
    * **Emergency Sequence** (Sequence)
      * `anomaly_detected` (Condition): Checks blackboard for a triggered sensor state.
      * `Consult_Gemini` (Action): Pauses the robot, takes an image, queries the Gemini API.
      * `Threat Confirmed?` (Condition): Checks if Gemini identified a valid threat.
      * `Execute_Containment` (Action): Triggers physical responses and API alerts.
    * **Patrol Sequence** (Sequence)
      * `Patrol` (Action): Navigates through predefined waypoints.
    * **Idle** (Action): Default standby state.

* **How "Consult_Gemini" works:**
  When an anomaly is detected, this leaf node halts the robot's movement. It captures the current frame from `/camera/image_raw` and sends it to the Google Gemini 1.5 Flash API, accompanied by a strict system prompt. The robot remains paused while it waits for the API to return a JSON response. Once received, the JSON is parsed, and the decision (`threat_detected`, `type`, `action`) is written back to the Behavior Tree's blackboard to inform the next steps in the `Emergency Sequence`.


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
            self.model = genai.GenerativeModel(
                'gemini-1.5-flash',
                system_instruction="You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )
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

        # The system_instruction is set in the GenerativeModel constructor above.

        try:
            response = self.model.generate_content([image])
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

**Gazebo World (`house.sdf`):**
The environment utilizes a standardized domestic setting, equipped with a `security_robot` model functioning as a differential drive unit with a mounted RGB camera sensor. The world is populated with specific trigger scenarios (e.g., visual models representing fire, armed individuals, electrical sparking points, and gas leak zones).

**Visualizing Actions:**
The Action phase visually demonstrates the robot's physical response:
*   **Hydro Spray (Fire):** Activation triggers a particle emitter plugin affixed to the robot, casting a directed stream of simulated water particles towards the fire model.
*   **Locking Doors (Intruder):** Upon the "Lock" command, a model visual plugin instantly transitions the door frame's color to bright red, and the physics engine enforces a joint velocity limit of 0, visibly sealing the perimeter.
*   **Electrical/Gas Response:** Employs similar visual cues; sparking particle effects cease instantly upon a "Cut Power" command, and a volumetric green gas cloud model scales to zero when the "Close Valve" action executes.


### 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—motion sensors blindly trigger on pets, shadows, and curtains, leading to alarm fatigue and ultimately, ignored real threats. **Dangcorp** shatters this paradigm with **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our autonomous robots don't just "see" motion; they *understand context*. They instantly differentiate a harmless flickering candle from a raging kitchen fire, or a family member from an armed intruder. Crucially, our **Simulation-First** architecture means we train and validate these complex AI decision loops across millions of procedurally generated, photorealistic home scenarios *before* manufacturing a single piece of hardware. This approach eliminates the immense capital costs of physical iteration, allowing us to deploy a battle-tested, zero-false-positive guardian that is infinitely scalable from day one.
