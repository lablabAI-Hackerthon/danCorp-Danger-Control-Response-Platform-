### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
    * `navigation_node` (Nav2 stack): Handles the autonomous movement and path planning for the robot's patrol routes.
    * `perception_node` (Camera/Lidar data collection): Gathers raw sensor data from Gazebo simulation and publishes it to ROS 2 topics.
    * `reasoning_node` (The Gemini Agent - Brain): Receives triggers and visual data, sends requests to the Gemini 1.5 Flash API, and decodes the threat analysis JSON to decide on actions.
    * `action_controller` (Interface to simulated actuators): Receives commands from the reasoning node and executes physical containment in Gazebo, such as locking doors or enabling a water spray particle emitter.
    * `cloud_reporter` (Handles Twilio/External API calls): Sends authenticated external alerts (e.g., Twilio SMS) to emergency services or the owner when a critical event is confirmed.

### 2. The Logic & Behavior Tree

* **Behavior Tree Outline:**
  We use a hierarchical behavior tree implemented via `py_trees`. The root is a Selector that prioritizes an Emergency Sequence over a Patrol Sequence or an Idle state.
  * **Root (Selector)**
    * **Emergency Sequence (Sequence)**
      * `anomaly_detected` (Condition: Checks if sensors indicate a possible issue)
      * `Consult_Gemini` (Action: Validates the anomaly visually)
      * `Execute_Containment` (Action: Triggers appropriate physical and cloud responses based on confirmation)
    * **Patrol Sequence (Sequence)**
      * `Patrol` (Action: Navigates through predefined waypoints)
    * **Idle (Action)**

* **"Consult_Gemini" Leaf:**
  The "Consult_Gemini" leaf acts as the critical decision-making bottleneck. When triggered, it first stops the robot's movement to ensure a clear view. It then captures the current image from the `/camera/image_raw` topic, and sends it to the Gemini 1.5 Flash LLM with our strict safety system prompt. Finally, it parses the resulting JSON decision to update the blackboard (e.g., `threat_detected`, `action`) so the subsequent `Execute_Containment` node knows exactly what to do. It uses a timeout (e.g., 10 seconds) to ensure the system does not hang indefinitely.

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
import concurrent.futures
import google.generativeai as genai
from PIL import Image as PILImage

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # API Key strict check
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY environment variable is missing or empty.")
            raise ValueError("GOOGLE_API_KEY environment variable must be set.")

        # Configure Gemini
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            'gemini-1.5-flash',
            generation_config={"response_mime_type": "application/json"}
        )
        self.get_logger().info('Gemini configured successfully in JSON mode.')

        # Subscriptions and Publishers
        self.image_sub = self.create_subscription(
            Image, '/camera/image_raw', self.image_callback, 10)
        self.trigger_sub = self.create_subscription(
            Bool, '/consult_gemini_trigger', self.trigger_callback, 10)
        self.command_pub = self.create_publisher(String, '/robot/command', 10)

        self.bridge = CvBridge()

        # Concurrency & Throttling
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._lock = threading.Lock()
        self._is_processing = False

        # Frame throttling params
        self.declare_parameter('min_interval', 1.0)
        self.min_interval = self.get_parameter('min_interval').value
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        self.trigger_active = False

        self.get_logger().info('Reasoning Agent Node Started.')

    def trigger_callback(self, msg):
        self.trigger_active = msg.data
        if self.trigger_active:
            self.get_logger().info("Trigger received. Waiting for next image frame...")

    def image_callback(self, msg):
        # Throttle processing based on min_interval
        current_time = self.get_clock().now()
        time_diff = (current_time.nanoseconds - self.last_processed_time.nanoseconds) / 1e9
        if time_diff < self.min_interval:
            return

        if not self.trigger_active:
            return

        # Ensure we don't process multiple images simultaneously
        with self._lock:
            if self._is_processing:
                return
            self._is_processing = True

        self.last_processed_time = current_time

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Offload API call to separate thread to prevent blocking ROS executor
            self.executor.submit(self.consult_gemini, pil_img)

            # Reset trigger after scheduling
            self.trigger_active = False

        except Exception as e:
            self.get_logger().error(f'Error converting image: {str(e)}')
            with self._lock:
                self._is_processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            response = self.model.generate_content([system_prompt, image])
            # Directly use the JSON response due to response_mime_type config
            text_response = response.text
            self.get_logger().info(f"Gemini Response: {text_response}")

            decision_data = json.loads(text_response)
            self.process_decision(decision_data)

        except json.JSONDecodeError as e:
            self.get_logger().error(f"Failed to decode Gemini JSON: {str(e)}")
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
        finally:
            with self._lock:
                self._is_processing = False

    def process_decision(self, data):
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data['type']} (Confidence: {data['confidence']})")
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.command_pub.publish(action_msg)
            self.get_logger().info(f"Published Action: {data['action']}")
        else:
            self.get_logger().info("No threat detected.")

    def destroy_node(self):
        # Clean up executor thread pool gracefully
        self.executor.shutdown(wait=True)
        super().destroy_node()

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

* **Gazebo World (`house.sdf`):**
  We will use Gazebo Fortress (Ignition) with a custom `house.sdf` file representing a multi-room residential layout. It will contain spawnable objects to simulate different anomalies (e.g., a candle, an armed intruder model, a stove, a smart breaker box). The robot model is equipped with a virtual RGB camera and generic range sensors.

* **Visualizing the "Action" Phase:**
  To make the demo highly visible to judges without relying on physical props:
  * **Fire (Hydro Spray):** A particle emitter plugin is attached to the robot's arm. Upon receiving the `Hydro Spray` action, the action controller sends an ignition transport command to enable the emitter, shooting a stream of blue "water" particles toward the detected fire.
  * **Intruder (Lock Doors):** The house's doors are configured with visual material plugins. Receiving the `Lock` command changes the targeted door's ambient color to bright **Red** and immediately sets its joint velocity and force limits to zero, simulating a securely locked barrier.
  * **Gas Leak:** We utilize a semitransparent green visual volume. The `Close Valve` action sends a command that scales the gas cloud model down to zero over a few seconds, visually representing the leak being contained.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**
Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ultimately, ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating Google Gemini 1.5 Flash as our reasoning engine, our autonomous robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire, or a family member from an armed intruder. Our **Simulation-First** strategy allows us to train, validate, and perfect these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This means we can deploy a battle-tested, AI-driven guardian that effectively solves the false-positive epidemic, scales infinitely at zero marginal physical cost during R&D, and is fundamentally smarter than anything on the market today.