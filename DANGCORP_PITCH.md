# Dangcorp: Danger Control & Response Platform

## 1. The Architecture & Tech Stack

* **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
* **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
* **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
* **Node Structure:**
  * `navigation_node` (Nav2 stack): Handles autonomous patrol and path planning through the simulated home.
  * `perception_node` (Camera/Lidar data collection): Publishes sensor data, specifically capturing the `/camera/image_raw` visual feed.
  * `reasoning_node` (The Gemini Agent - Brain): The core intelligence unit that subscribes to the visual feed, consults Gemini for anomaly detection, and publishes parsed actions.
  * `action_controller` (Interface to simulated actuators): Receives JSON commands to execute physical interventions in the simulation (e.g., spraying water, locking doors).
  * `cloud_reporter` (Handles Twilio/External API calls): Listens for confirmed threats and dispatches alerts to external authorities or homeowners.

## 2. The Logic & Behavior Tree

The behavior tree manages the robot's state transitions using `py_trees`:

* **Root** (Selector)
  * **Emergency Sequence** (Sequence)
    * `anomaly_detected` (Condition)
    * `Consult_Gemini` (Action)
    * `Threat Confirmed?` (Condition)
    * `Execute_Containment` (Action)
  * **Patrol Sequence** (Sequence)
    * `Patrol` (Action - waypoints)
  * `Idle` (Action)

**How "Consult_Gemini" Works:**
When the `anomaly_detected` condition returns True (via motion or sensor spike), the tree ticks the `Consult_Gemini` leaf.
1. **Pause**: The robot is commanded to halt its current trajectory.
2. **Capture**: It grabs the latest image frame from `/camera/image_raw`.
3. **Send**: The image is sent to the Google Gemini 1.5 Flash API with our specific system prompt.
4. **Parse**: It parses the returning JSON decision to determine if a threat exists and what action to take. The results are written to the blackboard, allowing `Execute_Containment` to fire if a threat is confirmed.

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
The simulated environment is constructed in Gazebo Fortress (Ignition). It features a standard residential layout equipped with simulated RGB cameras, LiDAR for navigation, and generic sensors for specific triggers (like gas levels). The robot is modeled with a differential drive setup and a sensor suite to explore the `house.sdf`.

**Visualizing Actions:**
To clearly demonstrate containment actions during the pitch without physical hardware:
* **Hydro Spray (Fire):** We attach a particle emitter plugin to the robot's end-effector. Upon executing the "spray" action, a ROS message enables the emitter, producing a visible stream of blue/white particles aimed at the fire model.
* **Locking Doors:** When a "lock" action is received, the simulation dynamically alters the door model's visual plugin, changing the door frame's color to bright red. Simultaneously, it sets the joint velocity limit to 0, completely immobilizing the simulated door.

## 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**
Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire, or a family member from an armed intruder. Our **Simulation-First** approach allows us to train and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single screw. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable and fundamentally smarter than anything on the market today.
