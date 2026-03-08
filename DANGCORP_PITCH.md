# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node`: Utilizes the Nav2 stack for autonomous patrol, obstacle avoidance, and path planning throughout the simulated home.
  * `perception_node`: Handles Camera and Lidar data collection, processing raw sensor feeds and publishing them to relevant ROS topics.
  * `reasoning_node`: The Gemini Agent (Brain). Subscribes to visual data, interfaces with the Gemini API to analyze context upon anomaly detection, and decides on actions.
  * `action_controller`: Interface to simulated actuators. Translates high-level JSON commands from the reasoning node into physical changes in the simulation (e.g., triggering a water spray particle emitter or locking a door).
  * `cloud_reporter`: Handles external API calls (like Twilio) to dispatch alerts and critical information to authorities or homeowners based on confirmed threats.

## 2. The Logic & Behavior Tree

The system is orchestrated using a Behavior Tree managed by `py_trees`, structured as follows:

*   **Root (Selector)**
    *   **Emergency Sequence (Sequence)**
        *   `anomaly_detected` (Condition: Triggered by a sensor threshold spike or initial visual cue)
        *   `Consult_Gemini` (Action: Deep reasoning and confirmation)
        *   `Execute_Containment` (Action: Physical response to confirmed threat)
    *   **Patrol Sequence (Sequence)**
        *   `Patrol` (Action: Navigates through predefined waypoints)
    *   **Idle (Action)**

**How the "Consult_Gemini" Leaf Works:**
When `anomaly_detected` returns SUCCESS, the `Consult_Gemini` leaf is executed. This node immediately pauses the robot to stabilize the camera view. It then captures the latest frame from the `/camera/image_raw` topic and transmits this image to the Google Gemini 1.5 Flash API along with a strict system prompt. The node waits for the API to analyze the context (e.g., distinguishing a stovetop flame from an uncontrolled fire) and parses the returned JSON decision. This decision dictates whether the tree proceeds to `Execute_Containment` or resets.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String, Bool
from cv_bridge import CvBridge
import cv2
import json
import os
import threading
import google.generativeai as genai
from PIL import Image as PILImage

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Priority: ROS 2 parameter, then environment variable
        self.declare_parameter('google_api_key', '')
        api_key_param = self.get_parameter('google_api_key').get_parameter_value().string_value
        self.api_key = api_key_param if api_key_param else os.environ.get("GOOGLE_API_KEY", "")

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        # Trigger for Consulting Gemini
        self.trigger_sub = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.trigger_active = False
        self.processing = False
        self.lock = threading.Lock()

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=self.api_key)
            system_instruction = (
                "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )
            self.model = genai.GenerativeModel(
                'gemini-1.5-flash',
                system_instruction=system_instruction
            )
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}')

        self.get_logger().info('Reasoning Agent Node Started.')

    def trigger_callback(self, msg):
        self.trigger_active = msg.data

    def image_callback(self, msg):
        if not self.model or not self.trigger_active:
            return

        with self.lock:
            if self.processing:
                return
            self.processing = True

        # Offload API call to a background thread
        thread = threading.Thread(target=self.process_image_thread, args=(msg,))
        thread.start()

    def process_image_thread(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)

            # Reset trigger after processing
            self.trigger_active = False

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
        finally:
            with self.lock:
                self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        try:
            # We don't need to pass the system prompt here as it's set in the model
            response = self.model.generate_content([image])
            text_response = response.text

            text_response = text_response.replace('```json', '').replace('```', '').strip()
            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            return json.loads(text_response)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data.get('type')} (Confidence: {data.get('confidence')})")

            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
            self.get_logger().info(f"Published Action: {data.get('action')}")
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

**Setting up `house.sdf` in Gazebo:**
We will use an indoor environment (`house.sdf`) featuring a variety of rooms. The security robot model, equipped with differential drive and a camera sensor (`/camera/image_raw`), patrols this world. We place props like a stove, doors, and a breaker box to serve as focal points for anomalies.

**Visualizing the "Action" Phase:**
Because we are utilizing Gazebo Fortress, we can simulate complex physical responses visually to demonstrate the MVP effectively:
*   **Hydro Spray (Fire):** When the `action_controller` receives a "spray" command, it enables a pre-configured particle emitter mounted on the robot's chassis, visibly spewing water particles onto the fire model.
*   **Locking Doors (Intruder):** Upon receiving a "lock" command, a ROS-Gazebo bridge plugin will trigger a visual material change—turning the target door's frame bright red—and dynamically set the door joint's velocity and effort limits to zero, effectively locking it.
*   **Gas Leak (Gas):** A green volumetric cloud represents a leak. The "close valve" command will simply trigger a script that scales this visual model down to zero over a few seconds, indicating the leak has been stopped.

## 5. The "SURGE" Pitch Narrative

Traditional home security is plagued by the "False Positive Problem"—systems simply detect motion, treating a swinging curtain or a family pet with the same urgency as an armed intruder, leading to alarm fatigue. **Dangcorp** solves this by introducing **Semantic Security**. Powered by Google Gemini 1.5 Flash, our autonomous robot doesn't just see; it *understands* context, instantly distinguishing a harmless candle from a raging house fire. Furthermore, our **Simulation-First** MVP approach allows us to iterate and validate this complex AI reasoning across thousands of procedurally generated emergency scenarios within Gazebo—all without the prohibitive costs and risks of early hardware prototypes. This means we can scale a battle-tested, truly intelligent guardian that acts decisively, bringing unprecedented safety to the modern home.
