# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the house.
    *   `perception_node` (Camera/Lidar data collection): Gathers and publishes visual and spatial data for analysis.
    *   `reasoning_node` (The Gemini Agent - Brain): The core intelligent module that interfaces with Gemini to analyze images for threats and determine required actions.
    *   `action_controller` (Interface to simulated actuators): Executes physical mitigation tactics, mapping high-level directives to simulated hardware actions (e.g., locking doors, spraying water).
    *   `cloud_reporter` (Handles Twilio/External API calls): Escalates confirmed threats to external stakeholders like homeowners or emergency services.

## 2. The Logic & Behavior Tree

The robot's operational logic is governed by a Behavior Tree managed via `py_trees`.

*   **Root Selector**
    *   **Emergency Sequence:**
        *   `anomaly_detected` (Condition): Checks if any simple sensor thresholds are breached.
        *   `Consult_Gemini` (Action): Pauses the robot, triggers the reasoning agent to assess the visual feed, and waits for a structured JSON response.
        *   `Execute_Containment` (Action): Carries out the specific countermeasure dictated by Gemini if a threat is confirmed.
    *   **Patrol Sequence:**
        *   `Patrol` (Action): Guides the robot through its standard route when no anomalies are present.
    *   **Idle** (Action): Fallback state.

**The "Consult_Gemini" Leaf:**
When triggered, this behavior node halts all robot movement to ensure a clear image. It captures the latest frame from the `/camera/image_raw` topic and transmits it to the Gemini 1.5 Flash API. Crucially, it waits for Gemini to process the image and return a JSON payload detailing its findings. Once parsed, the resulting decision (`threat_detected`, `type`, `action`) is written to the blackboard, driving the subsequent `Execute_Containment` behavior.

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
        self.declare_parameter('google_api_key', '')
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value
        if not api_key:
            api_key = os.environ.get('GOOGLE_API_KEY', '')

        self.subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.trigger_sub = self.create_subscription(Bool, '/consult_gemini_trigger', self.trigger_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.processing = False
        self.triggered = False
        self.lock = threading.Lock()

        self.model = None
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
            self.get_logger().warn(f'Gemini configuration failed: {e}.')

    def trigger_callback(self, msg):
        if msg.data:
            with self.lock:
                self.triggered = True

    def image_callback(self, msg):
        with self.lock:
            if not self.triggered or self.processing:
                return
            self.processing = True
            self.triggered = False

        # Offload processing to avoid blocking the ROS thread
        thread = threading.Thread(target=self.process_image, args=(msg,))
        thread.start()

    def process_image(self, msg):
        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.consult_gemini(pil_img)
            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
        finally:
            with self.lock:
                self.processing = False

    def consult_gemini(self, image):
        try:
            response = self.model.generate_content(image)
            return json.loads(response.text)
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)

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

**Gazebo World Setup (`house.sdf`):**
The environment is built using a standard residential Gazebo world model. The `security_robot` model is deployed within this space, featuring a simulated RGB camera for visual perception and distance-based heuristics to approximate a gas sensor.

**Visualizing Actions:**
*   **Hydro Spray (Fire):** Demonstrated by activating a particle emitter plug-in attached to the robot chassis, producing a visible stream effect aimed at the detected fire.
*   **Locking Doors:** When a lock command is executed, the affected door models utilize a visual plugin to change color (e.g., turning red) and their hinge joint velocity limits are set to zero to simulate physical containment.
*   **Electrical/Gas Responses:** Represented through state changes in the environment, such as disabling simulated lights for a power cut or hiding the visual gas cloud model upon closing a valve.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
