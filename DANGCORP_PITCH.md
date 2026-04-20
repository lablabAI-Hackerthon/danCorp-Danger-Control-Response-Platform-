# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated home.
    *   `perception_node` (Camera/Lidar data collection): Responsible for processing visual and sensor data streams and pushing them to ROS topics.
    *   `reasoning_node` (The Gemini Agent - Brain): Integrates with Google Gemini 1.5 Flash API to analyze image/sensor data and issue high-level commands.
    *   `action_controller` (Interface to simulated actuators): Receives JSON commands and translates them into simulated physical actions (e.g., locking doors, deploying hydro spray).
    *   `cloud_reporter` (Handles Twilio/External API calls): Manages external alerts to emergency services (Fire Dept, Police) or the home owner using Twilio APIs.

## 2. The Logic & Behavior Tree

The Dangcorp robot's core intelligence uses a Behavior Tree driven by `py_trees` to manage state transitions.

**State Flow:**
`Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`

*   **Idle:** The robot is docked or waiting for instructions.
*   **Patrol:** The robot navigates a pre-defined set of waypoints around the home using the `navigation_node`.
*   **anomaly_detected (Condition):** A fast, low-compute sensor threshold (e.g., spike in gas levels, sudden loud noise, or simple motion) is triggered.
*   **Consult_Gemini (Action Leaf):**
    *   *Pause Robot:* Halts the robot's movement to ensure a clear reading.
    *   *Capture Image:* Grabs a high-resolution snapshot from `/camera/image_raw`.
    *   *Send to LLM:* Transmits the image to the Gemini 1.5 Flash API along with a strict system prompt.
    *   *Parse Decision:* Waits for the parsed JSON payload indicating threat validity and required action.
*   **Execute_Containment:** Depending on Gemini's JSON output, the `action_controller` is engaged to mitigate the specific threat (e.g., closing valves, locking doors).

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

        api_key = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")
        genai.configure(api_key=api_key)

        system_instruction = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )
        self.model = genai.GenerativeModel(
            'gemini-1.5-flash',
            system_instruction=system_instruction,
            generation_config={"response_mime_type": "application/json"}
        )

    def image_callback(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.model.generate_content([pil_img])

            data = json.loads(response.text)
            if data.get('threat_detected'):
                action_msg = String()
                action_msg.data = json.dumps(data)
                self.publisher_.publish(action_msg)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

def main(args=None):
    rclpy.init(args=args)
    node = ReasoningAgent()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
```

## 4. The Simulation Environment Strategy

The Gazebo world (`house.sdf`) acts as our proving ground, featuring a modeled small residential layout equipped with simulated smart-home devices.

*   **Setup:** The world is populated with specific trigger scenarios. For example, a small particle emitter acts as a fire source in the kitchen, while a green visual cloud represents a gas leak. The `security_robot` model (differential drive base with camera/LiDAR) navigates this environment.
*   **Visualizing the "Action" Phase:** Since this is a digital twin, we use distinct visual cues for the demo:
    *   **Fire (Hydro Spray):** When the "spray" action is commanded, a particle emitter plugin on the robot activates, shooting blue visual particles towards the fire model.
    *   **Lockdown (Intruder):** Door models have visual plugins. When the "lock" command is executed, the door joint velocity limits are set to zero, and the door frame material instantly changes to bright **Red**.
    *   **Gas Leak (Close Valve):** When the robot triggers "close valve", the green gas cloud model is dynamically scaled down to zero size.

## 5. The "SURGE" Pitch Narrative

Traditional home security is fundamentally broken, relying on easily confused motion sensors that constantly cry wolf—triggering false alarms for a pet walking by or a flickering candle, which leads to alert fatigue and ignored real emergencies. **Dangcorp** flips the script with **Semantic Security**, a new paradigm powered by Google Gemini 1.5 Flash. Instead of just sensing motion, our robots actually *understand* the context of their environment in real time. Moreover, by building and testing entirely **Simulation-First**, we can procedurally generate and solve millions of edge-case scenarios—from kitchen fires to armed intruders—without spending a dime on hardware iteration. The result is a battle-tested, infinitely scalable software brain ready to be deployed to any robotic platform, providing unparalleled safety without the hardware headache.
