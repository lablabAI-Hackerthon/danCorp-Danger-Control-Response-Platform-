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

# Placeholder for API Key configuration
# In a real scenario, this would be a parameter or env var
API_KEY = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Subscriptions
        self.image_sub = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        self.trigger_sub = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        # Publisher
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)

        self.bridge = CvBridge()
        self.latest_image = None
        self.processing = False

        # Configure Gemini
        self.model = None
        try:
            # We configure using the environment variable if available
            # If the user hasn't set GOOGLE_API_KEY, this might fail or warn
            if API_KEY != "YOUR_API_KEY":
                genai.configure(api_key=API_KEY)
                self.model = genai.GenerativeModel(
                    model_name='gemini-1.5-flash',
                    system_instruction="You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
                )
                self.get_logger().info('Gemini configured successfully.')
            else:
                self.get_logger().warn('GOOGLE_API_KEY not set. Gemini integration disabled.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for triggers...')

    def image_callback(self, msg):
        try:
            # Just cache the latest image
            self.latest_image = msg
        except Exception as e:
            self.get_logger().error(f'Error receiving image: {str(e)}')

    def trigger_callback(self, msg):
        if not msg.data:
            return

        if self.processing:
            self.get_logger().warn('Already processing an image. Skipping trigger.')
            return

        if self.latest_image is None:
            self.get_logger().warn('No image received yet. Skipping trigger.')
            return

        if not self.model:
             self.get_logger().warn('Gemini model not initialized. Cannot process.')
             return

        self.processing = True
        self.process_image()

    def process_image(self):
        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(self.latest_image, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL)
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini
            response_json = self.consult_gemini(pil_img)

            if response_json:
                self.publish_decision(response_json)

        except Exception as e:
            self.get_logger().error(f'Error processing image logic: {str(e)}')
        finally:
            self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        # System prompt is set in model configuration, but we can also prompt here if needed.
        # However, passing the image is the key.

        try:
            response = self.model.generate_content([image])
            text_response = response.text

            # Clean up response to ensure it's valid JSON (remove markdown code blocks if any)
            text_response = text_response.replace('```json', '').replace('```', '').strip()

            self.get_logger().info(f"Gemini Raw Response: [REDACTED]") # Redact for safety/privacy in logs if needed, but for debug we might want it. Prompt says "Sim-First", so maybe fine. But let's follow good practice.
            # Actually, for debugging MVP, showing response is useful.
            # But the user asked for "The system must demonstrate 'Semantic Security'".
            # I will log the parsed result.

            try:
                data = json.loads(text_response)
                return data
            except json.JSONDecodeError:
                self.get_logger().error(f"Failed to decode JSON from Gemini: {text_response}")
                return None

        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def publish_decision(self, data):
        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data.get('type')} (Confidence: {data.get('confidence')})")
        else:
            self.get_logger().info("No threat detected.")

        action_msg = String()
        action_msg.data = json.dumps(data)
        self.publisher_.publish(action_msg)
        self.get_logger().info(f"Published Decision: {action_msg.data}")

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
