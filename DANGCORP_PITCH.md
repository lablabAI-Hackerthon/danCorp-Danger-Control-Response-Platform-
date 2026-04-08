### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles the autonomous patrol routing and obstacle avoidance.
  * `perception_node` (Camera/Lidar data collection): Gathers raw data from simulated sensors and handles basic filtering.
  * `reasoning_node` (The Gemini Agent - Brain): Receives visual and sensor data, prompts the Gemini LLM for analysis, and outputs actionable decisions.
  * `action_controller` (Interface to simulated actuators): Executes the physical containment actions requested by the reasoning node (e.g., spraying, locking).
  * `cloud_reporter` (Handles Twilio/External API calls): Manages outward communication, alerting the authorities or owner of confirmed threats.

### 2. The Logic & Behavior Tree

* **State Management (`py_trees`)**:
  - `Idle`: Robot awaits initialization or commands.
  - `Patrol`: Robot navigates predetermined waypoints in the simulated home.
  - `anomaly_detected`: Evaluates boolean triggers from simple sensors (e.g., motion or threshold spikes).
  - `Consult_Gemini`: Invoked if an anomaly is suspected.
  - `Execute_Containment`: Invoked if Gemini confirms a threat.

* **"Consult_Gemini" Leaf Operation**:
  When an anomaly is detected, this leaf triggers a sequence that first commands the robot base to halt, ensuring stable image capture. It grabs the latest frame from the camera topic, packages it with the system prompt, and makes a blocking (or carefully asynchronous) call to the Gemini 1.5 Flash API. The leaf pauses the behavior tree's progression until the API returns a JSON response, which it then parses to update the blackboard state, determining if the subsequent containment action should run.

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
        # Setup API Key from parameters or environment
        self.declare_parameter('google_api_key', '')
        api_key = self.get_parameter('google_api_key').value or os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")

        self.model = None
        if api_key and api_key != "YOUR_API_KEY":
            try:
                genai.configure(api_key=api_key)
                self.model = genai.GenerativeModel(
                    'gemini-1.5-flash',
                    system_instruction="You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}.",
                    generation_config={"response_mime_type": "application/json"}
                )
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().error(f'Gemini config failed: {e}')
        else:
            self.get_logger().error('Missing Google API Key. Gemini initialization skipped.')

        self.subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Rate limiting logic
        self.last_process_time = self.get_clock().now()
        self.min_process_interval = 1.0  # seconds

    def image_callback(self, msg):
        if not self.model:
            return

        current_time = self.get_clock().now()
        time_diff_sec = (current_time.nanoseconds - self.last_process_time.nanoseconds) / 1e9
        if time_diff_sec < self.min_process_interval:
            return

        self.last_process_time = current_time

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.model.generate_content([pil_img])
            decision = json.loads(response.text)

            if decision.get('threat_detected'):
                action_msg = String()
                action_msg.data = json.dumps(decision)
                self.publisher_.publish(action_msg)

        except Exception as e:
            self.get_logger().error(f'Error: {e}')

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

* **Setting up `house.sdf`**:
  The environment utilizes a standard residential floor plan containing our target elements: a kitchen, a living area, and entryways. The core robot model (`security_robot`) acts as the observer, constructed as a differential drive unit equipped with an RGB camera sensor linked to ROS via `ros_gz_bridge`.

* **Visualizing the Action Phase**:
  We map the simulated actions to distinct visual cues in Gazebo to clearly demonstrate cause and effect during the demo:
  - **Hydro Spray**: We attach a particle emitter plugin to the robot's front chassis. Upon receiving the `spray` command, an Ignition service call activates the emitter, spawning blue particle streams simulating water hitting the fire model.
  - **Locking Doors**: We script a visual plugin applied to the exterior door models. When the `lock` action is dispatched, the plugin alters the door frame's ambient visual color property to stark red, visually confirming the containment status.

### 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—motion sensors blindly trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire, or a family member from an intruder. Building **Simulation-First** in Gazebo allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means rapid iteration, zero physical hardware costs during development, and a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
