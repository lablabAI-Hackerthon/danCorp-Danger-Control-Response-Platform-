# Dangcorp MVP Pitch & Documentation

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
    * `navigation_node` (Nav2 stack): Handles robot movement and waypoint navigation.
    * `perception_node` (Camera/Lidar data collection): Gathers raw sensor data from Gazebo.
    * `reasoning_agent.py` (The Gemini Agent - Brain): Uses Google's Gemini 1.5 Flash to analyze images for context and threats, converting semantic understanding into structured JSON actions.
    * `action_controller.py` (Interface to simulated actuators): Receives JSON commands from the reasoning agent and executes physical actions in simulation (e.g., spraying water, locking doors).
    * `cloud_reporter.py` (Handles Twilio/External API calls): Subscribes to the command topic and alerts authorities or owners via the Twilio API when a threat is confirmed.

## 2. The Logic & Behavior Tree

* **State Management:** We use a hierarchical Behavior Tree built with `py_trees`. The root is a Selector that prioritizes sequences:
  * `Idle`: Base state.
  * `Patrol`: The robot follows a set of waypoints (`Patrol Sequence`).
  * `anomaly_detected`: A mock placeholder that halts patrol when an anomaly is spotted.
  * `Consult_Gemini`: A custom `ConsultGemini` leaf node that pauses the robot and publishes a trigger to the reasoning agent.
  * `Execute_Containment`: Triggered via the `/robot/command` topic to perform actions.
* **Consult_Gemini Functionality:** The `ConsultGemini` node publishes `True` to `/consult_gemini_trigger`, capturing an image and offloading it to the LLM. It returns `RUNNING` asynchronously until the `/robot/command` subscriber updates the `result_received` key on the blackboard.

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
import concurrent.futures
import threading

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

        self.declare_parameter('min_interval', 1.0)

        self.last_processed_time = rclpy.time.Time(nanoseconds=0)
        self._trigger_received = False
        self._is_processing = False
        self._lock = threading.Lock()
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        # Configure Gemini
        self.model = None
        if "GOOGLE_API_KEY" not in os.environ:
            raise KeyError("GOOGLE_API_KEY environment variable is missing")

        try:
            genai.configure(api_key=os.environ["GOOGLE_API_KEY"])
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        current_time = self.get_clock().now()
        min_interval = self.get_parameter('min_interval').value
        time_diff_sec = (int(current_time.nanoseconds) - int(self.last_processed_time.nanoseconds)) / 1e9

        if time_diff_sec < min_interval:
            return

        with self._lock:
            if self._is_processing:
                return
            self._is_processing = True

        self.last_processed_time = current_time
        self.executor.submit(self._process_image_async, msg)

    def _process_image_async(self, msg):
        try:

            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini
            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
        finally:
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
            text_response = response.text

            # Clean up response to ensure it's valid JSON (remove markdown code blocks if any)
            text_response = text_response.replace('```json', '').replace('```', '').strip()

            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            return json.loads(text_response)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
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

## 4. The Simulation Environment Strategy

The Gazebo world uses a `house.sdf` file representing the physical layout. Visual elements are essential for demonstrating the robot's physical response. When an action JSON command is passed to the `action_controller`:
* **Hydro Spray:** The controller activates a Gazebo particle emitter system on the robot's end-effector.
* **Lock Doors:** The joint velocity limits for door models are dynamically set to zero, and a visual plugin modifies the door frame texture to a red tint to indicate "Locked".
* **Cut Power / Close Valve:** Visual indicators, such as shutting off room lighting models or dropping a UI indicator graphic in Gazebo, show the system interaction.

## 5. The "SURGE" Pitch Narrative

The current paradigm of smart home security relies on dumb motion triggers, leading to costly false alarms. Dangcorp's MVP solves this by leveraging a **Simulation-First** development pipeline coupled with **Semantic Security**. Because we deploy purely in Gazebo first, we validate complex safety behaviors at zero hardware cost, instantly scaling test scenarios. Then, by piping visual streams through **Gemini 1.5 Flash**, the robot doesn't just see motion; it understands the difference between a romantic candle dinner and a dangerous grease fire. This intelligent reasoning layer eliminates the "False Positive" problem that plagues traditional alarms, allowing for decisive, autonomous containment.
