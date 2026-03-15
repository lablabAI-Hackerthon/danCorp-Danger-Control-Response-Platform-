### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:** Define the responsibilities for:
  * `navigation_node` (Nav2 stack): Handles autonomous movement, path planning, and obstacle avoidance as the robot patrols the simulated home environment.
  * `perception_node` (Camera/Lidar data collection): Gathers raw sensor data from the simulated Gazebo environment and publishes it to ROS 2 topics (e.g., `/camera/image_raw`).
  * `reasoning_node` (The Gemini Agent - Brain): Subscribes to sensor topics, triggers on anomalies, and sends images to the Gemini API for semantic analysis to determine if a threat is present.
  * `action_controller` (Interface to simulated actuators): Receives action commands (like "spray", "lock", "cut power", "close valve") and executes the corresponding physical changes in the Gazebo simulation.
  * `cloud_reporter` (Handles Twilio/External API calls): Listens for threat confirmations and sends external alerts to the appropriate authorities (Fire Dept., Police) or the Homeowner.

### 2. The Logic & Behavior Tree

* **Behavior Tree Outline:**
  We use `py_trees` to manage the robot's state with the following structure:
  * **Root (Selector):** Prioritizes emergency handling over routine patrol and idling.
    * **Emergency Sequence (Sequence):**
      * `anomaly_detected` (Condition): Checks if a sensor threshold (e.g., gas, sound, or initial visual motion) has spiked.
      * `Consult_Gemini` (Action): Pauses the robot, takes an image, and asks the LLM for analysis.
      * `Threat_Confirmed` (Condition): Checks if Gemini returned a confirmed threat from the JSON response.
      * `Execute_Containment` (Action): Issues commands to the `action_controller` and `cloud_reporter`.
    * **Patrol Sequence (Sequence):**
      * `Is_Battery_Low` (Condition - Inverted): Ensures the robot has power.
      * `Patrol` (Action): Moves the robot between pre-defined waypoints in the house.
    * **Idle (Action):** Default fallback state.

* **"Consult_Gemini" Leaf Explanation:**
  When the `Consult_Gemini` leaf is ticked, it first sends a zero-velocity command to the navigation stack to **pause the robot**. It then grabs the latest frame from the `/camera/image_raw` topic. The image is passed to the Google Gemini 1.5 Flash API alongside a strict system prompt. The node waits for the API response, parses the returned JSON string (e.g., `{'threat_detected': True, 'type': 'fire', 'action': 'spray', 'confidence': 0.98}`), and updates the Behavior Tree's blackboard. The robot remains paused until this decision is made, ensuring safe and deliberate operation.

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
        api_key = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")
        genai.configure(api_key=api_key)

        # System prompt as per requirements
        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )
        self.model = genai.GenerativeModel('gemini-1.5-flash', system_instruction=system_prompt)
        self.get_logger().info('Reasoning Agent Started.')

    def image_callback(self, msg):
        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (BGR to RGB)
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini
            response = self.consult_gemini(pil_img)
            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error processing image: {e}')

    def consult_gemini(self, image):
        try:
            # Send the image to the Gemini 1.5 Flash API
            response = self.model.generate_content(["Analyze this scene.", image])

            # Clean up response to ensure valid JSON (remove markdown)
            text_response = response.text.replace('```json', '').replace('```', '').strip()
            return json.loads(text_response)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {e}")
            return None

    def process_decision(self, data):
        # Publish the parsed action to /robot/command
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data.get('type')}")
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)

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

* **Gazebo World Setup (`house.sdf`):**
  We use a simulated house environment (`house.sdf`) equipped with standard rooms (kitchen, living room, entry). The environment includes a "security_robot" model (e.g., a blue box chassis) functioning via differential drive and featuring a mounted RGB camera sensor. We will scatter specific trigger models around the house—such as a visual fire pit, an intruder model, a sparking electrical panel, and a gas leak zone—to test each scenario.

* **Visualizing the "Action" Phase:**
  Since this is a simulation, we use visual cues to represent physical actions for the demo:
  * **Hydro Spray (Fire):** A particle emitter plugin attached to the robot's end-effector is toggled on when the "spray" action is triggered, shooting out blue water particles towards the fire.
  * **Locking Doors (Intruder):** The doors in the simulation have a visual plugin. Upon receiving a "lock" command, the door model's color dynamically changes to red, and its joint velocity limit is clamped to zero, physically stopping the simulated intruder.
  * **Cut Power (Sparks):** The lights in the affected room are turned off by disabling the light entity in Gazebo.
  * **Close Valve (Gas):** A green translucent cloud representing the gas leak is scaled down to zero, disappearing from the environment.

### 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—motion sensors blindly trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating Google Gemini 1.5 Flash directly into our edge reasoning loop, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Furthermore, our **Simulation-First** approach using Gazebo allows us to train, iterate, and validate these complex AI decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can rapidly scale up our testing without massive hardware costs, ultimately deploying a battle-tested, autonomous guardian that is fundamentally smarter and more reliable than anything on the market today.
