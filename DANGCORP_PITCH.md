### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
* `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the simulated home.
* `perception_node` (Camera/Lidar data collection): Gathers raw visual and spatial data from the environment and publishes to ROS topics.
* `reasoning_node` (The Gemini Agent - Brain): Receives visual data when anomalies are suspected, interfaces with the Gemini 1.5 Flash API to determine semantic context (is that a candle or a house fire?), and outputs structured JSON decisions.
* `action_controller` (Interface to simulated actuators): Listens for action commands from the reasoning node and triggers simulated physical responses (e.g., locking a door, triggering a particle emitter for spray).
* `cloud_reporter` (Handles Twilio/External API calls): Listens for confirmed threats and handles external communication, mocking API calls to alert owners or authorities.

### 2. The Logic & Behavior Tree

The robot's state is managed using a Behavior Tree (implemented with `py_trees`).

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `Anomaly Detected?` (Condition)
        *   `Consult_Gemini` (Action)
        *   `Threat Confirmed?` (Condition)
        *   `Execute_Containment` (Action)
    *   **Patrol Sequence** (Sequence)
        *   `Is Battery Low?` (Condition - Inverted)
        *   `Patrol Waypoints` (Action)
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
The `Consult_Gemini` leaf acts as the critical decision-making juncture. When an anomaly is detected (e.g., by a simple motion or sensor threshold trigger), this leaf is executed:
1. **Pause:** The robot halts its patrol to stabilize the camera.
2. **Capture:** It grabs a single frame from the `/camera/image_raw` topic.
3. **Send:** The image is sent to the Google Gemini 1.5 Flash API alongside a strict system prompt demanding structured JSON output regarding threat presence, type, and required action.
4. **Parse & Update:** The node waits for the JSON response, parses it, and updates the Behavior Tree's blackboard. If `threat_detected` is true, the tree proceeds to `Execute_Containment`.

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

**Gazebo World (`house.sdf`):**
The environment is built around a standard home model (e.g., an adapted AWS Robomaker Small House world) populated with specific hazard scenarios. The robot itself is a simple differential drive chassis equipped with a simulated RGB camera, LiDAR for navigation, and proximity sensors acting as a generic "gas sensor".

**Visualizing Actions for Demo:**
To clearly demonstrate the "Action" phase without complex manipulation hardware, we rely on visual simulation cues:
*   **Hydro Spray (Fire):** A particle emitter is attached to the robot. Upon receiving the "Hydro Spray" command, the emitter is activated, generating a visual stream of blue particles directed at the fire model.
*   **Locking Doors:** Doors are equipped with a visual plugin. When a "Lock" command targets a specific zone, the door frame's material color dynamically shifts to **Red**, and its joint velocity limit is clamped to zero, physically and visually locking it in the simulation.
*   **Close Valve (Gas Leak):** A gas leak is visualized as a scaling green volume. Closing the valve triggers an animation that scales this volume down to zero, representing containment.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
