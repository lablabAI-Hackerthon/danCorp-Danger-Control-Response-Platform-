# Dangcorp (Danger Control & Response Platform)

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol, mapping, and path planning to navigate the simulated home environment.
    *   `perception_node` (Camera/Lidar data collection): Responsible for gathering visual and depth data from the robot's sensors and publishing it to relevant ROS 2 topics.
    *   `reasoning_node` (The Gemini Agent - Brain): Subscribes to sensor data topics, triggers calls to the Gemini 1.5 Flash API for semantic analysis, and translates the JSON response into actionable commands.
    *   `action_controller` (Interface to simulated actuators): Receives parsed commands from the reasoning node and translates them into physical, simulated actions (e.g., locking doors, deploying hydro spray, cutting power).
    *   `cloud_reporter` (Handles Twilio/External API calls): Subscribes to the command topic and formats outbound messages to external authorities or owners via API when threats are confirmed.

## 2. The Logic & Behavior Tree

The robot's overarching state is managed by a `py_trees` Behavior Tree containing the following main states:

*   `Idle`: The robot waits for a command to start its routine.
*   `Patrol`: The robot follows a predefined set of waypoints using the `navigation_node`.
*   `anomaly_detected`: A condition node triggered by low-level sensor spikes or basic motion detection, interrupting the `Patrol` sequence.
*   `Consult_Gemini`: Action leaf that takes over upon anomaly detection.
*   `Execute_Containment`: Action sequence that runs if Gemini confirms a threat.

**The "Consult_Gemini" Leaf:**
When the `anomaly_detected` condition returns `SUCCESS`, the tree transitions to the `Consult_Gemini` action leaf. This leaf instantly halts the robot's movement (publishing a zero-velocity twist message). It then captures a single frame from the `/camera/image_raw` topic. This image, along with a hardcoded system prompt, is sent via an asynchronous API call to the Gemini 1.5 Flash API. The leaf node enters a `RUNNING` state while waiting. Once the API returns a JSON response, the leaf parses it. If `threat_detected` is `true`, it updates the blackboard, returns `SUCCESS`, and triggers the `Execute_Containment` sequence. If `false`, it returns `FAILURE`, and the tree resumes the `Patrol` behavior.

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
import google.generativeai as genai
from PIL import Image as PILImage
import concurrent.futures
import threading

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY environment variable is missing.")
            raise ValueError("GOOGLE_API_KEY environment variable is missing.")

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        self.trigger_sub = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.declare_parameter('min_interval', 1.0)
        self.min_interval = self.get_parameter('min_interval').value
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        self.trigger_active = False

        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.lock = threading.Lock()
        self._is_processing = False

        self.model = None
        try:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

    def trigger_callback(self, msg):
        self.trigger_active = msg.data

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self.trigger_active:
            return

        current_time = self.get_clock().now()
        time_diff = (current_time.nanoseconds - self.last_processed_time.nanoseconds) / 1e9
        if time_diff < self.min_interval:
            return

        with self.lock:
            if self._is_processing:
                return
            self._is_processing = True

        self.last_processed_time = current_time

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'CvBridge conversion error: {str(e)}')
            with self.lock:
                self._is_processing = False
            return

        self.executor.submit(self._process_image_task, cv_image)

    def _process_image_task(self, cv_image):
        try:
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
        finally:
            with self.lock:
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
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)

def main(args=None):
    rclpy.init(args=args)
    try:
        node = ReasoningAgent()
        rclpy.spin(node)
    except Exception as e:
        pass
    finally:
        if 'node' in locals():
            node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
```

## 4. The Simulation Environment Strategy

**Setting up `house.sdf` (Gazebo Fortress):**
The world is constructed using modular `sdf` elements for a typical residential floor plan (living room, kitchen, bedroom). We spawn the robot (using a generic URDF model equipped with differential drive and sensor payloads) at a designated charging dock. To simulate anomalies:
*   A "fire" model (with an integrated light source) is hidden under the floor and translated up on command.
*   A static human model holding a prop is spawned via an ROS service call for the intruder scenario.
*   An electrical box model is placed on a wall.

**Simulating the "Action" Phase:**
We leverage Gazebo's visual plugins and systems to provide immediate visual feedback for the demo:
*   **Hydro Spray:** The robot's URDF includes a particle emitter plugin configured to shoot blue/white spherical particles. The `action_controller` node calls a service to activate the emitter when "spray" is commanded.
*   **Lock Doors:** Important doors in `house.sdf` have a visual material plugin. Upon receiving a "lock" command, the `action_controller` publishes a message that changes the door's ambient color to bright red, signaling to the user that containment is achieved.
*   **Gas Leak / Cut Power:** We use light sources attached to models that toggle off (power cut) or particle emitters that cease (gas valve closed) based on topics published by the `action_controller`.

## 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—dumb motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, completely eliminates false positives, and is fundamentally smarter than anything on the market today.
