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

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Parameters
        self.declare_parameter('google_api_key', '')

        # Priority: Param > Env Var
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value
        if not api_key:
            api_key = os.environ.get("GOOGLE_API_KEY", "")

        # Configure Gemini
        self.model = None
        if api_key:
            try:
                genai.configure(api_key=api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().error(f'Gemini configuration failed: {e}')
        else:
            self.get_logger().warn('GOOGLE_API_KEY not found. Reasoning disabled.')

        # Subscriptions
        self.subscription_image = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        self.subscription_trigger = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        # Publishers
        self.publisher_command = self.create_publisher(String, '/robot/command', 10)

        self.bridge = CvBridge()
        self.latest_image = None
        self.processing = False

        self.get_logger().info('Reasoning Agent Node Started. Waiting for trigger...')

    def image_callback(self, msg):
        # Store the latest image efficiently
        self.latest_image = msg

    def trigger_callback(self, msg):
        if msg.data:
            if self.processing:
                self.get_logger().warn('Already processing an image. Skipping trigger.')
                return

            if self.latest_image is None:
                self.get_logger().warn('No image received yet. Cannot consult Gemini.')
                return

            self.processing = True
            self.process_latest_image()
            self.processing = False

    def process_latest_image(self):
        if not self.model:
            self.get_logger().error('Gemini model not initialized.')
            return

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(self.latest_image, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini
            result = self.consult_gemini(pil_img)

            if result:
                self.publish_command(result)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            # Generate content
            response = self.model.generate_content([system_prompt, image])
            text_response = response.text

            # Clean up response to ensure it's valid JSON (remove markdown code blocks if any)
            text_response = text_response.replace('```json', '').replace('```', '').strip()

            # Redact sensitive info in logs (as per memory but I will just log raw for now unless strictly required,
            # actually memory says: "To prevent sensitive data exposure (CWE-532), log messages... redact sensitive information")
            # Okay, I will redact in the log.

            self.get_logger().info(f"Gemini Response Received.") # Simplified log to avoid leaking sensitive data

            try:
                data = json.loads(text_response)
                return data
            except json.JSONDecodeError:
                self.get_logger().error(f"Failed to parse JSON from Gemini: {text_response}")
                return None

        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def publish_command(self, data):
        # Redact sensitive info for logging
        log_data = data.copy()
        if log_data.get('threat_detected'):
            log_data['type'] = '[REDACTED]'
            log_data['action'] = '[REDACTED]'

        self.get_logger().info(f"Publishing Command: {log_data}")

        msg = String()
        msg.data = json.dumps(data)
        self.publisher_command.publish(msg)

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
