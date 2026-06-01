# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning.
  * `perception_node` (Camera/Lidar data collection): Publishes sensor data to topics.
  * `reasoning_node` (The Gemini Agent - Brain): Interfaces with the Gemini 1.5 Flash API to analyze imagery and determine threats.
  * `action_controller` (Interface to simulated actuators): Receives commands and triggers Gazebo plugins (particle emitters, color changes) to simulate physical containment.
  * `cloud_reporter` (Handles Twilio/External API calls): Transmits structured alerts to external authorities or owners based on verified threats.

## 2. The Logic & Behavior Tree

The system is orchestrated by a `py_trees` Behavior Tree that runs on a 1.0 Hz tick cycle, transitioning smoothly between routine tasks and emergency responses.

*   **Tree Structure:**
    *   **Root** (Selector)
        *   **Emergency Sequence** (Sequence)
            *   `anomaly_detected` (Condition)
            *   `Consult_Gemini` (Action)
            *   `Threat Confirmed?` (Condition)
            *   `Execute_Containment` (Action)
        *   **Patrol Sequence** (Sequence)
            *   `Patrol Waypoints` (Action)
        *   **Idle** (Action)

*   **"Consult_Gemini" Leaf:**
    When the `anomaly_detected` node triggers, execution moves to the `Consult_Gemini` leaf. This action handles the asynchronous communication with the LLM:
    1.  **Pause**: Commands the robot to hold its current position.
    2.  **Capture**: Requests a frame from the `/camera/image_raw` topic.
    3.  **Send**: Pushes the image to the Gemini 1.5 Flash API along with the strict system prompt for JSON generation.
    4.  **Parse & Wait**: The node returns a `RUNNING` status while it waits for the API callback. Once the JSON decision is parsed and published to `/robot/command`, it writes the results to the Behavior Tree blackboard.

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

# Placeholder for API Key configuration
# In a real scenario, this would be a parameter or env var
API_KEY = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")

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

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=API_KEY)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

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

The physical consequences of the system's decisions are simulated in a realistic `house.sdf` Gazebo Fortress world.

*   **Setup:** We utilize a procedurally generated residential map, heavily populating it with mock sensors (e.g., thermal bounds for fire, proximity checks against invisible "gas leak" collision volumes). The robot navigates via Nav2 and streams visual data from an attached RGB-D camera sensor.
*   **Action Visualizations:**
    *   **Hydro Spray (Fire):** When Gemini outputs `{'action': 'spray'}`, the `action_controller` node sends a message to an Ignition plugin attached to the robot's end-effector. This toggles a particle emitter, spraying blue/white particles over the affected mesh.
    *   **Lock Doors (Intruder):** Upon receiving `{'action': 'lock'}`, the visual plugin targeting the home's door models executes a color shift to vivid **Red** and immediately forces the joint velocity limit to 0, physically preventing traversal in the simulation.
    *   **Close Valve (Gas Leak):** A localized green cloud particle effect simulating the leak is dynamically scaled to zero to visually verify the containment action.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to iterate on, and fundamentally smarter than anything on the market today.
