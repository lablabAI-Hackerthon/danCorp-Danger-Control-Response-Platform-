# Dangcorp MVP Deliverables

### 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Responsible for the robot's physical movement in the simulation. It computes paths around the simulated home and avoids obstacles.
  * `perception_node` (Camera/Lidar data collection): Gathers raw sensor data from the simulated Gazebo environment and publishes it to ROS topics (e.g., `/camera/image_raw`).
  * `reasoning_node` (The Gemini Agent - Brain): Serves as the high-level semantic processor. It subscribes to sensor topics, packages the data, and sends it to the Gemini API for threat analysis.
  * `action_controller` (Interface to simulated actuators): Receives JSON commands from the reasoning node and translates them into physical simulation actions (e.g., toggling a particle emitter for water, or changing a joint state to lock a door).
  * `cloud_reporter` (Handles Twilio/External API calls): Listens for confirmed threats and interacts with external REST APIs to notify authorities (Fire Dept, Police, or Owner).

### 2. The Logic & Behavior Tree

Using `py_trees`, the robot's state is managed via a root Selector that prioritizes an Emergency Sequence over a Patrol Sequence:

* **Root** (Selector)
  * **Emergency Sequence** (Sequence)
    * `anomaly_detected` (Condition): Checks the blackboard to see if a sensor threshold (e.g., gas, basic motion) has been triggered.
    * `Consult_Gemini` (Action): The leaf that consults the LLM.
    * `Execute_Containment` (Action): Executes the action specified by Gemini.
  * **Patrol Sequence** (Sequence)
    * `Patrol` (Action): Moves between waypoints.
  * **Idle** (Action): Default fallback state.

**How the "Consult_Gemini" leaf works:**
When the `anomaly_detected` condition evaluates to True, the `Consult_Gemini` leaf becomes active. Its first step is to pause the robot's current navigation goal to ensure a stable camera shot. It then captures the latest image frame from the `/camera/image_raw` topic. This image, along with a strict system prompt, is sent to the Google Gemini 1.5 Flash API. The leaf waits (blocking or async) for the API response. Once the response is received, the leaf parses the JSON payload. If a threat is confirmed (`threat_detected: true`), it writes the `type` and `action` to the Behavior Tree's blackboard and returns `SUCCESS`, allowing the `Execute_Containment` node to proceed.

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
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Parameter for API Key
        self.declare_parameter('google_api_key', os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY"))
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value

        # Rate Limiting setup
        self.min_process_interval = 1.0 # 1.0 Hz
        self.last_process_time = None

        # Configure Gemini
        self.model = None
        if not api_key or api_key == "YOUR_API_KEY":
            self.get_logger().error('Google API Key is missing or set to YOUR_API_KEY. Gemini model initialization skipped.')
        else:
            try:
                genai.configure(api_key=api_key)
                system_prompt = (
                    "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                    "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
                )
                self.model = genai.GenerativeModel(
                    'gemini-1.5-flash',
                    system_instruction=system_prompt,
                    generation_config={"response_mime_type": "application/json"}
                )
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        current_time = self.get_clock().now()
        if self.last_process_time is not None:
            time_diff = (current_time.nanoseconds - self.last_process_time.nanoseconds) / 1e9
            if time_diff < self.min_process_interval:
                return

        self.last_process_time = current_time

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

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        try:
            # System prompt is now persistent in the GenerativeModel constructor
            response = self.model.generate_content([image])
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

The Gazebo world (`house.sdf`) serves as our procedurally definable testbed. We start with a standard residential layout equipped with standard collision meshes and visual textures.

**Visualizing the "Action" Phase:**
To clearly demonstrate the robot's physical response without requiring complex fluid dynamics or physical lock mechanisms, we use visual and particle cues native to Ignition Gazebo:
*   **Hydro Spray (Fire):** We attach a particle emitter plugin to the robot's chassis. When the `action_controller` receives the "Hydro Spray" command, it publishes a boolean flag to the emitter's topic, triggering a burst of blue/white particles directed at the fire model.
*   **Lock Doors (Intruder):** Doors in the simulation are modeled with specific material properties. Upon receiving a "Lock" command, a visual plugin dynamically alters the ambient/diffuse color of the door frame to **Red**, signifying a locked state to the judges, while simultaneously setting the joint's velocity limit to zero to prevent the model from opening.
*   **Gas Leak:** A translucent green, expanding sphere model represents a gas leak. Closing the valve triggers a script that gradually scales the sphere down to zero, visually confirming containment.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire, or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to develop, and fundamentally smarter than anything on the market today.
