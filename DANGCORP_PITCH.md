# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Manages the robot's autonomous movement around the house.
  * `perception_node` (Camera/Lidar data collection): Gathers sensory data from the simulated environment.
  * `reasoning_node` (The Gemini Agent - Brain): Interfaces with the Gemini API to analyze visual feeds for threats.
  * `action_controller` (Interface to simulated actuators): Receives commands to actuate systems like smart locks, breakers, and valves.
  * `cloud_reporter` (Handles Twilio/External API calls): Transmits alerts to homeowners or emergency services based on JSON triggers.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (via `py_trees`) to robustly handle states: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

The tree uses a **Root Selector** to prioritize emergencies over routine tasks.
1. **Emergency Sequence**: Starts if `anomaly_detected` is triggered.
2. **Consult_Gemini Leaf**: When an anomaly is suspected, the robot pauses its motion to gather steady visual data. It captures a frame from `/camera/image_raw` and sends it to the Gemini 1.5 Flash LLM alongside our strict system prompt. The node waits up to 10 seconds for the API to return the parsed JSON decision.
3. **Execute_Containment**: If Gemini confirms a threat, the robot executes the physical action (e.g., lock doors, spray water) and alerts the authorities.

## 3. The "Gemini Reasoning Node" (Code Skeleton)

The `reasoning_agent.py` node handles the visual assessment utilizing the Google Gemini API. It prompts the LLM to act as a safety robot, searching for threats like fire, weapons, gas, or sparks, and demands a strictly formatted JSON output.

```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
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

        # Configure API Key securely via parameters or environment fallback
        self.declare_parameter('google_api_key', '')
        api_key = self.get_parameter('google_api_key').value or os.environ.get("GOOGLE_API_KEY")

        self.bridge = CvBridge()
        self.processing = False
        self.lock = threading.Lock()

        try:
            genai.configure(api_key=api_key)
            system_prompt = (
                "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )
            self.model = genai.GenerativeModel('gemini-1.5-flash', system_instruction=system_prompt)
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}')
            self.model = None

        self.subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.trigger_sub = self.create_subscription(String, '/consult_gemini_trigger', self.trigger_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)

    def trigger_callback(self, msg):
        self.get_logger().info('Gemini consultation triggered.')

    def image_callback(self, msg):
        if not self.model or self.processing:
            return

        with self.lock:
            self.processing = True

        threading.Thread(target=self._process_image_thread, args=(msg,)).start()

    def _process_image_thread(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.model.generate_content([pil_img])
            text_response = response.text.replace('```json', '').replace('```', '').strip()
            data = json.loads(text_response)

            if data.get('threat_detected'):
                action_msg = String()
                action_msg.data = json.dumps(data)
                self.publisher_.publish(action_msg)

        except Exception as e:
            self.get_logger().error(f"Processing error: {str(e)}")
        finally:
            with self.lock:
                self.processing = False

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

**Gazebo World (`house.sdf`) Setup:**
The base simulation uses a standard simulated home environment (e.g., `house.sdf`). The `security_robot` is modeled as a differential drive platform (blue box chassis equipped with two wheels) and features a camera sensor for situational awareness.

**Visualizing Actions for the Demo:**
* **Fire / Hydro Spray:** We utilize Gazebo's particle emitter systems. When a fire is detected and the "spray" action triggers, a particle emitter on the robot's end-effector is enabled, shooting a visual water spray at the fire model.
* **Intruder / Lock Doors:** Doors in the simulation are configured with visual plugins. Upon receiving the "lock" command, the door frame's color shifts to RED and its joint velocity limit is forced to zero, demonstrating the lockdown state.
* **Gas Leak / Close Valve:** Gas clouds are visualized using a translucent green model. Actuating the "close valve" command hides or shrinks the gas model to indicate the leak has been mitigated.
* **Electrical Fault / Cut Power:** Spark effects can be deactivated, and lighting models in the room dimmed, simulating the smart breaker cutting the power.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
