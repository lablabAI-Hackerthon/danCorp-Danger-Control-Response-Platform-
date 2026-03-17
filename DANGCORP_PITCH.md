# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning around the home environment.
    *   `perception_node` (Camera/Lidar data collection): Collects visual and spatial data to publish to sensor topics.
    *   `reasoning_node` (The Gemini Agent - Brain): The core logic unit that interfaces with Gemini 1.5 Flash for high-level semantic threat analysis.
    *   `action_controller` (Interface to simulated actuators): Executes physical actions in the simulation, such as locking doors or deploying a hydro spray.
    *   `cloud_reporter` (Handles Twilio/External API calls): Connects to external APIs to send alerts to authorities (Police/Fire) or the home owner.

## 2. The Logic & Behavior Tree

We use a Behavior Tree (implemented with `py_trees`) to manage the robot's state dynamically.

**Tree Structure:**
*   **Root** (Selector)
    *   **Emergency Sequence** (Sequence)
        *   `Anomaly Detected?` (Condition) - Triggered by basic sensor threshold or motion.
        *   `Consult_Gemini` (Action) - The core semantic reasoning leaf.
        *   `Threat Confirmed?` (Condition) - Checks the parsed JSON from Gemini.
        *   `Execute_Containment` (Action) - Triggers action_controller and cloud_reporter.
    *   **Patrol Sequence** (Sequence)
        *   `Is Battery Low?` (Condition - Inverted)
        *   `Patrol Waypoints` (Action)
    *   **Idle** (Action)

**"Consult_Gemini" Leaf Explanation:**
When an anomaly is suspected (e.g., motion detected, sensor threshold crossed), this leaf triggers. It performs the following steps:
1.  **Pause**: Stops the robot's movement to ensure a clear image.
2.  **Capture**: Takes a snapshot from the `/camera/image_raw` topic.
3.  **Send**: Transmits the image to the Google Gemini 1.5 Flash API with a specific system prompt.
4.  **Parse**: Waits for the JSON response containing the threat assessment.
5.  **Update Blackboard**: Writes the result (`threat_detected`, `type`, `action`) to the Behavior Tree blackboard for subsequent nodes to use.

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

**Gazebo World (`house.sdf`):**
*   We use a standard home environment (e.g., AWS Robomaker Small House world) modified for our specific scenarios, defined in `worlds/house.sdf`.
*   **Sensors**: The robot is equipped with a simulated RGB camera, LiDAR, and a generic "gas sensor" (simulated by checking distance to a "gas leak" model).

**Visualizing Actions:**
*   **Hydro Spray (Fire):** We use a particle emitter attached to the robot's end-effector. When the "Hydro Spray" action is triggered, we publish a message to enable the emitter, creating a visual spray effect onto the simulated fire model.
*   **Locking Doors:** Doors are models with a visual plugin. When the "Lock" command is received, the plugin changes the door frame's color to **Red** and sets the joint velocity limit to 0 (effectively locking it).
*   **Cut Power (Electrical Fault):** When triggered, the simulation turns off specific point lights in the environment to represent the power being cut.
*   **Gas Leak:** A visual "green cloud" model represents gas. When the valve is closed, this model is hidden or scaled down to zero.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**

Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging fire or a family member from an intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically reduces hardware iteration costs, and is fundamentally smarter than anything on the market today.
