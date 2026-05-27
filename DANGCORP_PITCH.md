# Dangcorp (Danger Control & Response Platform)

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous path planning and patrolling of the simulated home environment.
    *   `perception_node` (Camera/Lidar data collection): Gathers raw visual and spatial data, publishing sensor streams to ROS 2 topics.
    *   `reasoning_node` (The Gemini Agent - Brain): Subscribes to the perception streams. When an anomaly is flagged, it acts as the semantic engine by sending visual data to the Gemini API to ascertain the true nature of the event.
    *   `action_controller` (Interface to simulated actuators): Receives confirmed threat actions (e.g., "lock doors", "spray water") and commands the simulated environment's joints, particles, or visual plugins accordingly.
    *   `cloud_reporter` (Handles Twilio/External API calls): Listens for critical actions and interfaces with external communication APIs to alert the authorities or the homeowner in real-time.

## 2. The Logic & Behavior Tree

We use a hierarchical Behavior Tree (via `py_trees`) to orchestrate the robot's high-level state logic.

**Tree Flow:**
*   **Root** (Selector)
    *   **Emergency Sequence**
        *   `anomaly_detected` (Condition: Is there an initial sensor spike or motion?)
        *   `Consult_Gemini` (Action: Determine semantic context of the anomaly)
        *   `Execute_Containment` (Action: Execute physical response based on Gemini's assessment)
    *   **Patrol** (Action: Navigate standard waypoints)
    *   **Idle** (Action: Standby mode)

**How "Consult_Gemini" works:**
The `Consult_Gemini` leaf acts as the critical decision-making bottleneck. When triggered by the `anomaly_detected` condition, this node will:
1.  **Pause** the robot's current navigation or patrol task to ensure visual stability.
2.  **Capture** a high-resolution frame from the perception system (`/camera/image_raw`).
3.  **Send** this image along with a strict system prompt to the Gemini 1.5 Flash API.
4.  **Parse** the strictly formatted JSON response to extract the threat assessment (`threat_detected`, `type`, `action`).
5.  Based on the parsed JSON decision, the node succeeds (moving on to `Execute_Containment`) or fails (falling back to `Patrol`).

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
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Configure Gemini API
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY missing!")
            raise ValueError("GOOGLE_API_KEY is required.")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
        self.get_logger().info('Reasoning Agent Started. Waiting for images...')

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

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
            # The API returns raw JSON since response_mime_type is configured
            return json.loads(response.text)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data['type']} (Confidence: {data['confidence']})")
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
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

To simulate real-world home emergencies safely and robustly, we deploy the robot in a Gazebo Fortress environment built around `house.sdf`.

**Setting up the `house.sdf` Environment:**
*   The SDF file defines the physical structure of a standard residential home (walls, rooms, furnishings).
*   We embed targeted points of interest—such as a kitchen stove (fire risk), a main doorway (intruder risk), and an electrical panel (fault risk).
*   The robot spawns equipped with standard autonomous navigation sensors (LiDAR, RGB-D Camera).

**Visualizing the "Action" Phase for Demos:**
Since we cannot deploy physical robots for a hackathon, we rely on Gazebo plugins to demonstrate successful containment:
*   **Hydro Spray (Fire Response):** We use Gazebo's built-in particle emitter plugin attached to a node on the robot. When the `Execute_Containment` triggers a "spray" action, a ROS message enables the emitter, blasting visual water particles onto the simulated fire.
*   **Door Locking (Intruder Response):** For an intruder scenario, the containment command triggers a visual plugin that instantly changes the designated door frame's material color to an unmistakable **Red** and updates its joint properties to a locked, immovable state.
*   **Gas Leak Control:** We represent a gas leak with a localized green particle cloud. Activating the "Close Valve" command smoothly toggles the particle emitter's generation rate to zero, visually validating the response.

## 5. The "SURGE" Pitch Narrative

Traditional home security is broken—plagued by the "False Positive" problem where basic motion sensors cannot distinguish between a flickering candle, a jumping cat, or an actual house fire. Enter **Dangcorp**. We are pioneering **Semantic Security** by putting the massive reasoning capabilities of Google Gemini 1.5 Flash straight into the brain of an autonomous patrol robot. When our system detects an anomaly, it doesn't just trigger a blind alarm; it pauses, looks, and *understands* the context of the threat in real-time, executing precise physical containment strategies only when a true danger is confirmed. By embracing a **Simulation-First** development model in Gazebo, we can procedurally generate and validate millions of edge-case scenarios—from armed robberies to electrical faults—without the staggering costs and risks of physical hardware iterations. We are building an infinitely scalable, hyper-intelligent guardian that finally brings true peace of mind to the smart home.
