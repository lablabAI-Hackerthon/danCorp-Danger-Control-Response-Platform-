# Dangcorp (Danger Control & Response Platform)

**"Simulation-First" MVP for Autonomous Home Safety**

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the simulated home.
    *   `perception_node` (Camera/Lidar data collection): Gathers data from the environment and publishes to relevant ROS topics (e.g., `/camera/image_raw`).
    *   `reasoning_node` (The Gemini Agent - Brain): Interfaces with the Gemini API to analyze images for threats and outputs structured JSON decisions.
    *   `action_controller` (Interface to simulated actuators): Receives commands from the reasoning node and triggers physical responses in simulation (e.g., activating hydro spray, locking doors, closing valves).
    *   `cloud_reporter` (Handles Twilio/External API calls): Manages communication to external services to alert the homeowner, fire department, or police.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state. The flow is as follows: `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `Anomaly Detected?` (Condition: Checks sensor thresholds or basic motion detection)
        *   `Consult_Gemini` (Action: Explained below)
        *   `Threat Confirmed?` (Condition: Checks the boolean output from Gemini)
        *   `Execute_Containment` (Action: Triggers the action controller based on the threat type)
    *   **Patrol Sequence** (Sequence)
        *   `Is Battery Low?` (Condition - Inverted)
        *   `Patrol Waypoints` (Action: Navigation)
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected (e.g., motion detected, sensor threshold crossed), this leaf triggers. It performs the following steps:
1.  **Pause**: Commands the robot to stop moving to ensure a clear image.
2.  **Capture**: Takes a snapshot from the `/camera/image_raw` topic.
3.  **Send**: Transmits the image to the Google Gemini 1.5 Flash API with the strict system prompt to ensure structured output.
4.  **Parse**: Waits for and parses the JSON response containing the threat assessment.
5.  **Update Blackboard**: Writes the result (`threat_detected`, `type`, `action`) to the Behavior Tree blackboard, allowing the subsequent `Execute_Containment` node to take appropriate action if a threat is confirmed.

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
API_KEY = os.environ.get("GOOGLE_API_KEY")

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
            if not API_KEY:
                raise ValueError("GOOGLE_API_KEY environment variable is missing.")
            genai.configure(api_key=API_KEY)
            # Ensure native JSON output
            self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().error(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')
            raise ValueError(f"Failed to initialize Gemini: {e}")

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

**Gazebo World (`house.sdf`):**
We set up a standard home environment (e.g., modifying an AWS Robomaker Small House world) loaded via an SDF file in Gazebo Fortress. This environment includes specific zones configured for our four core scenarios (e.g., a kitchen for fire/gas, living room for intrusion). The simulated robot is equipped with generic RGB camera and Lidar sensor plugins, along with a custom proximity-based "gas sensor" that triggers when close to a specific hidden model in the simulation.

**Visualizing Actions (Demo Strategy):**
To visually demonstrate the robot's physical response ("Action phase") during the pitch:
*   **Fire (Hydro Spray):** We attach a particle emitter plugin to the robot's model. When the `action_controller` receives the "Hydro Spray" command, it publishes a message to enable the emitter, creating a visible water spray effect directed at the fire model.
*   **Intruder (Lock Doors):** Doors are modeled with visual plugins. Upon receiving a "Lock doors" command, the plugin immediately changes the door frame's color to bright **Red** and locks the joint constraints, signifying the containment.
*   **Gas Leak (Close Valve):** We represent the gas leak using a translucent green visual model. Closing the valve (triggered by an action command) triggers a script that gradually scales the gas visual model down to zero, showing the leak has stopped.
*   **Electrical Fault (Cut Power):** A smart breaker panel model changes its LED visual from green to red, accompanied by turning off the lights in the affected simulated room.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—dumb motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from an uncontrolled house fire, or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This means we can iterate rapidly without the massive capital burn of traditional robotics, eventually deploying a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.