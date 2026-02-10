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
import numpy as np

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Subscribers
        self.image_sub = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.trigger_sub = self.create_subscription(
            Bool,
            '/gemini/trigger',
            self.trigger_callback,
            10)

        # Publisher
        self.command_pub = self.create_publisher(String, '/robot/command', 10)

        self.bridge = CvBridge()
        self.latest_cv_image = None

        # Configure Gemini
        self.api_key = os.environ.get("GOOGLE_API_KEY")
        self.model = None

        if self.api_key:
            try:
                genai.configure(api_key=self.api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().error(f'Gemini configuration failed: {e}')
        else:
            self.get_logger().warn('GOOGLE_API_KEY not found. Gemini will not work.')

        self.get_logger().info('Reasoning Agent Node Started.')

    def image_callback(self, msg):
        try:
            self.latest_cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'Error converting image: {e}')

    def trigger_callback(self, msg):
        if not msg.data:
            return

        self.get_logger().info('Trigger received. Consulting Gemini...')

        if self.latest_cv_image is None:
            self.get_logger().warn('No image available to analyze.')
            return

        if not self.model:
            self.get_logger().error('Gemini model not initialized.')
            return

        self.process_image(self.latest_cv_image)

    def process_image(self, cv_image):
        try:
            # Convert BGR to RGB for PIL
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            system_prompt = (
                "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
            )

            response = self.model.generate_content([system_prompt, pil_img])
            text_response = response.text

            # Clean response
            text_response = text_response.replace('```json', '').replace('```', '').strip()
            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            # Parse JSON
            data = json.loads(text_response)

            # Publish command
            msg = String()
            msg.data = json.dumps(data)
            self.command_pub.publish(msg)
            self.get_logger().info(f"Published Command: {data.get('action', 'None')}")

        except Exception as e:
            self.get_logger().error(f"Error processing with Gemini: {str(e)}")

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
