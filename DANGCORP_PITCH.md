# Dangcorp: Danger Control & Response Platform

**"Simulation-First" MVP for Autonomous Home Safety**

### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol, waypoints, and path planning around the simulated home.
  * `perception_node` (Camera/Lidar data collection): Gathers sensor data, publishing images from the robot's camera to ROS topics like `/camera/image_raw`.
  * `reasoning_node` (The Gemini Agent - Brain): Subscribes to visual feeds and triggers, querying the Gemini 1.5 Flash API to analyze semantic security contexts and determine threats.
  * `action_controller` (Interface to simulated actuators): Receives JSON commands from the reasoning node and executes physical containment strategies (e.g., spraying water, locking doors).
  * `cloud_reporter` (Handles Twilio/External API calls): Listens for confirmed threats and dispatches alerts to external services, simulating calls to the Fire Dept, Police, or Homeowner.

### 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented via `py_trees`) to manage the robot's state: `Idle` → `Patrol` → `anomaly_detected` → `Consult_Gemini` → `Execute_Containment`.

* **Tree Structure:** The Root Selector prioritizes an `Emergency Sequence` over the `Patrol Sequence`.
  * **Emergency Sequence:**
    1. `CheckAnomaly`: Acts as a condition. If a sensor threshold is crossed or motion detected, it sets the `sensor_trigger` blackboard key to `True`.
    2. `ConsultGemini`: A critical action leaf. It triggers the reasoning agent to pause the robot, capture an image, send it to the LLM, and parse the JSON decision. It waits until `result_received` is true on the blackboard.
    3. `ExecuteContainment`: If a threat is confirmed, this node executes the necessary physical action and unconditionally resets the `sensor_trigger` to prevent infinite loops.
  * **Patrol Sequence:** The robot follows waypoints if no anomalies are detected.

* **How "Consult_Gemini" works:** When triggered by the behavior tree, it publishes to a trigger topic (`/consult_gemini_trigger`). This pauses the robot and commands the `reasoning_agent` to capture the latest image from `/camera/image_raw`. The agent sends this image along with a strict system prompt to the Gemini API. While waiting for the API response, the behavior tree node returns `RUNNING`. Once the agent publishes the JSON decision to `/robot/command`, the behavior tree updates its blackboard (`result_received=True`) and proceeds to containment if a threat was identified.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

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

        # ROS 2 Parameter for API Key
        self.declare_parameter('google_api_key', os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY"))
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value

        self.subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.trigger_sub = self.create_subscription(Bool, '/consult_gemini_trigger', self.trigger_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.model = None
        self.triggered = False
        self.processing = False
        self.lock = threading.Lock()

        if not api_key or api_key == "YOUR_API_KEY":
            self.get_logger().error('Missing GOOGLE_API_KEY. Skipping Gemini initialization.')
        else:
            try:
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
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().error(f'Gemini config failed: {e}')

    def trigger_callback(self, msg):
        if msg.data:
            with self.lock:
                self.triggered = True
                self.get_logger().info('Trigger received. Waiting for next image...')

    def image_callback(self, msg):
        with self.lock:
            if not self.triggered or self.processing:
                return
            self.processing = True
            self.triggered = False

        if not self.model:
            self.get_logger().error('Model not initialized.')
            self.reset_state()
            return

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Offload to background thread
            threading.Thread(target=self.consult_gemini, args=(pil_img,)).start()
        except Exception as e:
            self.get_logger().error(f'Image processing error: {e}')
            self.reset_state()

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')
        try:
            response = self.model.generate_content([image])
            data = json.loads(response.text)
            self.process_decision(data)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {e}")
        finally:
            self.reset_state()

    def process_decision(self, data):
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data.get('type')} (Conf: {data.get('confidence')})")
        else:
            self.get_logger().info("No threat detected.")

        action_msg = String()
        action_msg.data = json.dumps(data)
        self.publisher_.publish(action_msg)
        self.get_logger().info(f"Published Command: {action_msg.data}")

    def reset_state(self):
        with self.lock:
            self.processing = False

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

* **Gazebo World (`house.sdf`):** We deploy a custom simulated environment featuring a `security_robot` model (a blue box chassis with a differential drive and a camera sensor) navigating through a home layout.
* **Visualizing Actions:**
  * **Fire (Hydro Spray):** When the robot triggers a "spray" action, a ROS message enables a particle emitter plugin attached to the robot's end-effector, visually simulating water extinguishing the fire.
  * **Intruder (Lock Doors):** Door models in the simulation use a visual plugin. Receiving a "lock" command changes the door's color to **Red** and sets its joint velocity limit to 0, locking it in place.
  * **Electrical Fault (Cut Power):** Simulation triggers a lighting change (turning off point lights) to represent a smart breaker cutting power.
  * **Gas Leak (Close Valve):** A green volumetric cloud represents the leak. Closing the valve scales this model down to zero, neutralizing the visual threat.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train, iterate, and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This rapid software-driven scaling means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to develop, and fundamentally smarter than anything on the market today.
