# Dangcorp: Danger Control & Response Platform
**"Simulation-First" MVP for Autonomous Home Safety**

### 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated home.
    *   `perception_node` (Camera/Lidar data collection): Captures sensory input and publishes images (`/camera/image_raw`) and LiDAR data.
    *   `reasoning_node` (The Gemini Agent - Brain): The core logic node that interfaces with Gemini. It receives images, requests analysis, and publishes actions to `/robot/command`.
    *   `action_controller` (Interface to simulated actuators): Receives commands and triggers visual effects or physical states in Gazebo (e.g., locking doors, emitting particles).
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends notifications to authorities (Fire Dept., Police) or the homeowner when a threat is validated.

### 2. The Logic & Behavior Tree

We use a hierarchical Behavior Tree (implemented using `py_trees`) to manage the robot's state:

**Tree State Flow:** `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`

*   **Root Selector:** Chooses between an Emergency Sequence, Patrol Sequence, and Idle state based on condition flags.
*   **Patrol Sequence:** The robot follows waypoints unless interrupted by low battery or anomaly detection.
*   **Emergency Sequence:** If an anomaly (e.g. motion, sensor spike) is detected, this sequence runs.
*   **"Consult_Gemini" Leaf:**
    *   **Pause:** Halts the robot's Nav2 movement.
    *   **Capture:** Takes a snapshot from `/camera/image_raw`.
    *   **Send:** Transmits the image to the Gemini 1.5 Flash API alongside the safety protocol prompt.
    *   **Parse:** Parses the returned JSON decision (`threat_detected`, `type`, `action`, `confidence`).
    *   **Update Blackboard:** Writes the decision to the tree's blackboard. If the threat is confirmed, the sequence advances to `Execute_Containment` to dispatch physical or external API responses.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

The `reasoning_agent.py` script serves as the Brain of Dangcorp.
*   **Subscribes to:** `/camera/image_raw`
*   **Publishes to:** `/robot/command` (with JSON strings of actions to execute)
*   **System Prompt:** *"You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: `{'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}`."*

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

# Parameter/env var for API Key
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

    def image_callback(self, msg):
        if not self.model: return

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
            text_response = response.text.replace('```json', '').replace('```', '').strip()
            return json.loads(text_response)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
            self.get_logger().info(f"Published Action: {data['action']}")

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

*   **Gazebo World Setup (`house.sdf`):** We use a customized version of an existing residential indoor world (e.g., AWS Robomaker Small House) tailored with specific interactive elements for our core scenarios. The robot traverses this space outfitted with simulated LiDAR, RGB cameras, and an arbitrary "gas proximity" trigger setup.
*   **Visualizing Actions (Containment Execution):**
    *   **Fire / Hydro Spray:** An actively modeled particle emitter is linked to the robot's end effector or base. When the "spray" action string is parsed via `/robot/command`, a ROS message toggles the emitter flag, visualizing water dousing.
    *   **Intruder / Locking Doors:** Simulated doors employ a visual Gazebo plugin. Upon receiving a "lock" signal, the plugin drops the joint velocity limit to 0 (disabling physics turning) and flips the doorframe's albedo map or material color to **Red** as a visual indicator for "Locked Status".
    *   **Gas Leak / Close Valve:** A volumetric visual "green cloud" model defines a local gas pocket. When the action is commanded to close the valve, the cloud model's scale collapses to zero, signaling successful containment.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**
Traditional home security suffers from the "Cat Problem"—motion sensors trigger indiscriminately on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By seamlessly integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantaneously distinguishing a harmless flickering candle from a raging house fire, or a returning family member from an armed intruder. Crucially, our **Simulation-First** development pipeline allows us to train, iterate, and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This ensures we can rapidly iterate software and scale deployment with zero upfront hardware risk, ultimately delivering a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
