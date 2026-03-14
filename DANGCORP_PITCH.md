# Dangcorp: Danger Control & Response Platform

### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated house.
  * `perception_node` (Camera/Lidar data collection): Publishes raw sensor data to ROS topics for downstream consumption.
  * `reasoning_node` (The Gemini Agent - Brain): Core logic unit interfacing with Gemini to process visual and sensor data for threat detection.
  * `action_controller` (Interface to simulated actuators): Translates reasoning outputs into simulated physical actions (e.g., spraying water, locking doors).
  * `cloud_reporter` (Handles Twilio/External API calls): Manages external communications, sending alerts to authorities or homeowners upon threat confirmation.

### 2. The Logic & Behavior Tree

We implement a Behavior Tree (using `py_trees`) to manage state: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

* **Root** (Selector)
  * **Emergency Sequence** (Sequence)
    * `anomaly_detected` (Condition)
    * `Consult_Gemini` (Action)
    * `threat_confirmed` (Condition)
    * `Execute_Containment` (Action)
  * **Patrol Sequence** (Sequence)
    * `battery_check` (Condition)
    * `Patrol` (Action)
  * **Idle** (Action)

**Consult_Gemini Leaf Explanation:**
When an `anomaly_detected` condition triggers, this leaf performs the following steps:
1. **Pause:** Stops the robot's movement to ensure a clear image.
2. **Capture:** Takes a snapshot from the `/camera/image_raw` topic.
3. **Send:** Transmits the image via the Google Gemini 1.5 Flash API along with a strict JSON-forcing system prompt.
4. **Parse:** Waits for the JSON response containing the threat assessment decision.
5. **Update Blackboard:** Updates the Behavior Tree blackboard (`threat_detected`, `type`, `action`) so the `Execute_Containment` node knows exactly how to respond.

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

# Parameterize or use env var for API Key
API_KEY = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')
        # Subscribes to camera topic
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        # Publishes parsed action to robot command topic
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

        # Specific System Prompt
        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            response = self.model.generate_content([system_prompt, image])
            text_response = response.text

            # Clean up response to ensure valid JSON (remove markdown blocks)
            text_response = text_response.replace('```json', '').replace('```', '').strip()

            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            return json.loads(text_response)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        # Publish parsed action to the command topic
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

* **Gazebo World Setup (`house.sdf`):** We use a standard simulated home environment configured with standard robotic plugins. The robot chassis acts as our MVP platform and is equipped with a simulated RGB camera for vision, a 2D LiDAR for navigation, and mock sensors mapping spatial distances to "threats" (e.g., proximity to a gas leak model triggering a simulated spike).
* **Visualizing the "Action" Phase:** For a compelling hackathon demo, we translate physical actions into high-visibility graphical updates in Gazebo:
  * **Hydro Spray (Fire):** We attach a particle emitter plugin to the robot. Upon sending the "Hydro Spray" command, the node toggles the emitter, creating a cascading water-particle effect.
  * **Locking Doors (Intruder):** Door models are fitted with visual plugin hooks. Issuing the "Lock" action changes the color of the door frame to stark **Red** and artificially sets its joint velocity limits to 0.
  * **Gas Leak:** We represent gas with a translucent green particle cloud. Executing the "Close Valve" command sends a topic message that either scales the cloud down to zero or simply hides the model entirely.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**
Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire, or a family member from an armed intruder. Furthermore, our **Simulation-First** approach lets us iteratively train and validate these complex AI decision loops across thousands of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to iterate, and fundamentally smarter than anything on the market today.
