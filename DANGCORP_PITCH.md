# Dangcorp: Danger Control & Response Platform

**Role:** Senior Robotics Solutions Architect and CTO
**Project:** Dangcorp (Danger Control & Response Platform)

---

### 1. The Architecture & Tech Stack

Our Simulation-First MVP leverages the following powerful technologies:

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for advanced physics modeling, including fluid dynamics for water spraying and volumetric effects for gas clouds.
*   **Reasoning Engine:** Google Gemini 1.5 Flash API. This is our semantic security core, delivering incredibly fast, highly accurate context analysis with structured JSON outputs.
*   **Node Structure:**
    *   `navigation_node`: Handles autonomous movement and patrol routing utilizing the Nav2 stack.
    *   `perception_node`: Responsible for Camera and LiDAR data collection within the simulated environment.
    *   `reasoning_node`: The Gemini Agent "Brain". It interfaces with the visual data and queries Gemini 1.5 Flash to make split-second threat assessments.
    *   `action_controller`: The interface bridging the brain's decisions to simulated physical actuators (valves, doors, breakers).
    *   `cloud_reporter`: An asynchronous node that handles external alerting via Twilio SMS API integrations when threats are contained.

### 2. The Logic & Behavior Tree

We utilize a deterministic, hierarchical Behavior Tree (implemented using `py_trees`) to robustly manage the state of the Dangcorp robot:

*   `Idle` ➔ `Patrol` ➔ `anomaly_detected` ➔ `Consult_Gemini` ➔ `Execute_Containment`

**The "Consult_Gemini" Leaf:**
When the `anomaly_detected` node triggers (simulating a basic sensor threshold break like motion or gas), the robot execution enters the `Consult_Gemini` leaf. This immediately pauses the robot's physical movement. The node takes a snapshot from the `/camera/image_raw` topic and sends the raw image data directly to the Gemini 1.5 Flash API along with our strict JSON schema prompt. The node enters a non-blocking wait state until the API returns a threat analysis. Once parsed, it writes the result to the Behavior Tree blackboard, allowing the sequence to progress to physical containment if the threat is verified.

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
import google.generativeai as genai
from PIL import Image as PILImage
import concurrent.futures
import threading
from dangcorp.utils import sanitize_log_input

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        self.bridge = CvBridge()
        self.latest_image = None
        self._is_processing = False
        self.processing_lock = threading.Lock()

        # ThreadPoolExecutor for offloading Gemini API calls
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        # Retrieve API Key securely without hardcoded fallbacks
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            error_msg = "GOOGLE_API_KEY environment variable is not set."
            self.get_logger().error(error_msg)
            raise ValueError(error_msg)

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=api_key)
            # Use raw JSON response mode
            self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            error_msg = f"Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is valid."
            self.get_logger().error(error_msg)
            raise ValueError(error_msg) from e

        # Subscriptions and Publishers
        self.image_subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.trigger_subscription = self.create_subscription(Bool, '/consult_gemini_trigger', self.trigger_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)

        self.get_logger().info('Reasoning Agent Node Started. Waiting for triggers...')

    def image_callback(self, msg):
        self.latest_image = msg

    def trigger_callback(self, msg):
        if msg.data:
            with self.processing_lock:
                if self._is_processing:
                    return
                self._is_processing = True
            self.executor.submit(self.process_latest_image)

    def process_latest_image(self):
        try:
            if self.latest_image is None or not self.model: return

            cv_image = self.bridge.imgmsg_to_cv2(self.latest_image, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.consult_gemini(pil_img)
            if response: self.process_decision(response)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
        finally:
            with self.processing_lock:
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
            sanitized_response = sanitize_log_input(text_response)
            self.get_logger().info(f"Gemini Raw Response: {sanitized_response}")
            return json.loads(text_response)
        except json.JSONDecodeError as e:
            self.get_logger().error(f"Failed to decode Gemini JSON response: {e}")
            return None
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            threat_type = sanitize_log_input(data.get('type'))
            action_taken = sanitize_log_input(data.get('action'))
            confidence = data.get('confidence')

            self.get_logger().warn(f"THREAT DETECTED: {threat_type} (Confidence: {confidence})")

            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
            self.get_logger().info(f"Published Action: {action_taken}")
        else:
            self.get_logger().info("No threat detected.")

    def destroy_node(self):
        self.get_logger().info('Shutting down Reasoning Agent executor...')
        self.executor.shutdown(wait=True)
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    try:
        node = ReasoningAgent()
        rclpy.spin(node)
    except ValueError as e:
        print(f"Initialization Error: {e}")
    except KeyboardInterrupt: pass
    finally:
        if 'node' in locals(): node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
```

### 4. The Simulation Environment Strategy

Our setup relies on a modified `house.sdf` environment within Gazebo Fortress, bridging to ROS 2.

*   **World Setup:** The SDF loads a procedurally generated residential floorplan. The robot model operates natively within this space with attached simulated sensors (RGB camera, 2D LiDAR) bridging their topics to ROS 2.
*   **Visualizing Actions:**
    *   **Hydro Spray (Fire):** We attach a directional Gazebo particle emitter to the robot chassis. When the `action_controller` node receives a "spray" command, it publishes a boolean to a topic the particle emitter subscribes to, visually rendering a water stream onto the simulated fire.
    *   **Locking Doors:** Standard door models are augmented with a visual plugin. Receiving a "lock" command changes the frame's material color to red and simultaneously sets the hinge joint's velocity limits to zero, rigidly locking it in the physics engine.
    *   **Electrical/Gas Shutdowns:** Smart breakers and gas valves are modeled with state indicators (e.g., an LED mesh changing from green to grey).

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train, iterate, and rigorously validate these complex decision-making loops across millions of edge-case scenarios in the cloud *before* we manufacture a single piece of hardware. This fundamentally rewrites the economics of robotics, letting us deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
