# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated house.
    *   `perception_node` (Camera/Lidar data collection): Gathers visual data and sensor readings from Gazebo and publishes them.
    *   `reasoning_node` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini. It receives anomalies, sends images to Gemini for assessment, and outputs actionable decisions in JSON format.
    *   `action_controller` (Interface to simulated actuators): Executes physical actions in the simulation, such as activating the hydro spray or locking doors.
    *   `cloud_reporter` (Handles Twilio/External API calls): Sends alerts to external services like Twilio for notifying authorities or the homeowner.

## 2. The Logic & Behavior Tree

The behavior of the robot is managed by a Behavior Tree using `py_trees`. The tree evaluates conditions and triggers actions based on a hierarchical state mechanism.

**State Flow:**
`Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`

*   **Idle**: The robot remains in a resting state (e.g., at a charging station).
*   **Patrol**: The robot moves through a sequence of waypoints in the simulated house.
*   **anomaly_detected**: If sensors register a spike (e.g., gas levels) or vision detects unexpected movement, this condition succeeds and halts the patrol.
*   **Consult_Gemini**: This action pauses the robot. It captures a snapshot from the camera, queries the Gemini API with a strict system prompt, waits up to 10 seconds for a response, and updates the Behavior Tree blackboard with the result (`threat_detected`, `type`, `action`). The robot remains paused until this node completes.
*   **Execute_Containment**: If Gemini confirms a threat, this action triggers the `action_controller` to execute simulated containment (e.g., spraying water) and activates the `cloud_reporter` for API alerts.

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
import threading
import concurrent.futures

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Security constraint: Fail fast if API key is missing
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY environment variable is missing!")
            raise ValueError("GOOGLE_API_KEY must be set.")

        genai.configure(api_key=api_key)

        # Configure model to strictly return JSON
        self.model = genai.GenerativeModel(
            'gemini-1.5-flash',
            generation_config={"response_mime_type": "application/json"}
        )

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        # Trigger from Behavior Tree
        self.trigger_sub = self.create_subscription(
            String,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Throttle configuration
        self.min_interval = 1.0
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        # Execution Threading Setup
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._is_processing = False
        self.lock = threading.Lock()

        self.get_logger().info('Reasoning Agent Node Started. Waiting for triggers...')

    def trigger_callback(self, msg):
        self.get_logger().info('Received consult trigger from Behavior Tree.')
        # In a full implementation, this might capture the latest image
        # Here we rely on the image callback which also runs

    def image_callback(self, msg):
        now = self.get_clock().now()
        time_diff = (now.nanoseconds - self.last_processed_time.nanoseconds) / 1e9

        if time_diff < self.min_interval:
            return

        with self.lock:
            if self._is_processing:
                return
            self._is_processing = True

        self.last_processed_time = now

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Offload API call to executor
            self.executor.submit(self._process_image_async, pil_img)

        except Exception as e:
            self.get_logger().error(f'Error processing image via CvBridge: {str(e)}')
            with self.lock:
                self._is_processing = False

    def _process_image_async(self, image):
        try:
            response = self.consult_gemini(image)
            if response:
                self.process_decision(response)
        finally:
            with self.lock:
                self._is_processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini API...')

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            response = self.model.generate_content([system_prompt, image])
            text_response = response.text
            self.get_logger().info(f"Gemini Raw JSON Response: {text_response}")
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
            self.get_logger().info(f"Published Action: {data.get('action')} to /robot/command")
        else:
            self.get_logger().info("No threat detected by Gemini.")

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)

    # We allow the ValueError to bubble up if API key is missing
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

The Gazebo world (`house.sdf`) acts as the primary validation sandbox for Dangcorp's reasoning agents. We utilize a realistic home model loaded with interactive smart devices and hazard simulators.

*   **Setup (`house.sdf`)**: We define a residential layout with specific waypoints for the patrol route. The environment includes simulated smart home components: smart breakers, electric gas valves, and automated door locks, all exposing ROS 2 plugin interfaces.
*   **Visualizing Actions for the Demo**:
    *   **Hydro Spray (Fire Scenario)**: Triggering a water spray activates a `gazebo_ros_particle_emitter` plugin attached to the robot's arm, releasing a visible burst of blue particles.
    *   **Door Locking (Intruder Scenario)**: When the robot locks doors, a Gazebo visual plugin changes the color of the door frames to a bright red emissive texture and sets the joint velocity limit to 0, physically preventing them from being opened.
    *   **Cut Power/Close Valve**: We use simple color changes on electrical panel models (from green to red) or hiding hazard representations (e.g., scaling down a green gas cloud model) to visually indicate the hazard has been contained.

## 5. The "SURGE" Pitch Narrative

Traditional home security suffers from the "Cat Problem"—motion sensors blindly trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to iterate, and fundamentally smarter than anything on the market today.
