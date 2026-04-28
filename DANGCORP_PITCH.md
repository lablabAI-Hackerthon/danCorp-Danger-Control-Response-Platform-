# Dangcorp: Danger Control & Response Platform

### 1. The Architecture & Tech Stack

*   **OS/Middleware:** Ubuntu 22.04 + ROS 2 Humble.
*   **Simulation:** Gazebo Fortress (Ignition) for physics (water spraying, gas clouds).
*   **Reasoning Engine:** Google Gemini 1.5 Flash API (for speed and JSON output).
*   **Node Structure:**
    *   `navigation_node` (Nav2 stack): Handles autonomous patrol, path planning, and movement within the simulated home environment.
    *   `perception_node` (Camera/Lidar data collection): Responsible for gathering raw sensory data from the virtual environment and publishing it to ROS topics.
    *   `reasoning_node` (The Gemini Agent - Brain): The core decision-making unit that subscribes to sensor data, queries the Gemini 1.5 Flash API for semantic analysis, and outputs structured commands.
    *   `action_controller` (Interface to simulated actuators): Translates high-level commands (e.g., "lock doors") into physical simulation changes (e.g., stopping joint velocity).
    *   `cloud_reporter` (Handles Twilio/External API calls): Manages external communications, sending alerts to authorities or homeowners when a threat is confirmed.

### 2. The Logic & Behavior Tree

We utilize `py_trees` to manage the robot's state through a structured Behavior Tree.

**State Flow:** `Idle` -> `Patrol` -> `anomaly_detected` -> `Consult_Gemini` -> `Execute_Containment`.

**The "Consult_Gemini" Leaf:**
When an anomaly is detected (e.g., via a simulated sensor spike), the tree reaches the `Consult_Gemini` node. This node immediately halts the robot's movement. It triggers the reasoning agent to capture the latest frame from the `/camera/image_raw` topic. This image is sent to the Google Gemini 1.5 Flash API alongside a strict prompt demanding a JSON response. The robot remains paused until the API returns the JSON decision. The JSON is parsed, and if a threat is confirmed, the result is written to the blackboard, allowing the tree to proceed to the `Execute_Containment` sequence.

### 3. The "Gemini Reasoning Node" (Code Skeleton)

The `reasoning_agent.py` node handles visual analysis using Gemini 1.5 Flash.

```python
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String, Bool
from cv_bridge import CvBridge
import json
import os
import google.generativeai as genai
from PIL import Image as PILImage

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY environment variable is not set.")
            raise ValueError("GOOGLE_API_KEY missing")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})

        self.subscription = self.create_subscription(Image, '/camera/image_raw', self.image_callback, 10)
        self.trigger_sub = self.create_subscription(Bool, '/consult_gemini_trigger', self.trigger_callback, 10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.is_triggered = False
        self.last_process_time = self.get_clock().now()
        self.min_process_interval = 1.0 # Max 1.0 Hz

    def trigger_callback(self, msg):
        self.is_triggered = msg.data

    def image_callback(self, msg):
        if not self.is_triggered:
            return

        current_time = self.get_clock().now()
        dt = (current_time.nanoseconds - self.last_process_time.nanoseconds) / 1e9
        if dt < self.min_process_interval:
            return

        self.last_process_time = current_time
        self.is_triggered = False # Reset after processing

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='rgb8')
            pil_img = PILImage.fromarray(cv_image)

            system_prompt = (
                "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )

            response = self.model.generate_content([system_prompt, pil_img])
            data = json.loads(response.text)

            if data.get('threat_detected'):
                action_msg = String()
                action_msg.data = json.dumps(data)
                self.publisher_.publish(action_msg)

        except Exception as e:
            self.get_logger().error(f"Error: {e}")

def main(args=None):
    rclpy.init(args=args)
    node = ReasoningAgent()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
```

### 4. The Simulation Environment Strategy

**Gazebo Setup (`house.sdf`):** We use Gazebo Fortress to host `house.sdf`, a detailed residential environment equipped with interactive models (doors, windows, breaker boxes).

**Visualizing Actions:**
*   **Fire/Hydro Spray:** We attach a particle emitter plugin to the robot's nozzle. When the "spray" action is commanded, the `action_controller` publishes a true boolean to the emitter's topic, creating a visual water spray effect that interacts with a simulated fire.
*   **Intruder/Lock Doors:** Door models utilize a visual plugin. Upon receiving the "lock" command, the script sets the door joint's velocity limit to zero (physically locking it) and changes the door frame material color to red to visually signify the locked state to the audience.
*   **Gas/Close Valve:** The gas leak is represented by an expanding green volumetric cloud. Closing the valve scales the cloud model down to zero over time.

### 5. The "SURGE" Pitch Narrative

**Scaling Safety, Minus the Hardware Headache.**
Traditional home security suffers from the "Cat Problem"—motion sensors trigger on pets, shadows, and curtains, leading to alarm fatigue and ignored threats. **Dangcorp** solves this by introducing **Semantic Security**. By integrating **Google Gemini 1.5 Flash**, our robots don't just "see" motion; they *understand* context, instantly distinguishing a harmless candle from a raging house fire, or a family member from an armed intruder. Our **Simulation-First** approach allows us to train, iterate, and validate these complex decision-making loops across millions of procedurally generated home scenarios *before* we manufacture a single piece of hardware. This means we can deploy a battle-tested, AI-driven guardian that is infinitely scalable, dramatically cheaper to develop, and fundamentally smarter than anything on the market today.
