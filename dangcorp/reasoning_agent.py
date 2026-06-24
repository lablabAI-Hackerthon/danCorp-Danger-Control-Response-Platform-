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
        self.command_pub = self.create_publisher(String, '/robot/command', 10)

        self.bridge = CvBridge()
        self.latest_image = None
        self.processing = False

        # Configure Gemini
        # Prioritize ROS parameter, then Env Var
        self.declare_parameter('google_api_key', '')
        api_key = self.get_parameter('google_api_key').value

        if not api_key:
            api_key = os.environ.get("GOOGLE_API_KEY")

        self.model = None
        if api_key:
            try:
                genai.configure(api_key=api_key)
                self.system_instruction = (
                    "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                    "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
                )
                self.model = genai.GenerativeModel('gemini-1.5-flash', system_instruction=self.system_instruction)
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().error(f'Gemini configuration failed: {e}')
        else:
             self.get_logger().warn('GOOGLE_API_KEY not found. Reasoning will not work.')

        self.get_logger().info('Reasoning Agent Node Started.')

    def image_callback(self, msg):
        self.latest_image = msg

    def trigger_callback(self, msg):
        if msg.data:
            if self.processing:
                self.get_logger().info('Already processing an image. Skipping.')
                return

            if self.latest_image:
                self.get_logger().info('Trigger received. Analyzing latest image...')
                self.process_image()
            else:
                self.get_logger().warn('Trigger received but no image available.')

    def process_image(self):
        if not self.model:
            self.get_logger().error('Gemini model not initialized.')
            return

        self.processing = True
        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(self.latest_image, desired_encoding='bgr8')
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Call Gemini
            response = self.model.generate_content(pil_img)

            text_response = response.text
            self.get_logger().info(f"Gemini Raw Response: {text_response}")

            # Clean and parse JSON
            json_str = text_response.replace('```json', '').replace('```', '').strip()
            data = json.loads(json_str)

            # Publish result
            msg = String()
            msg.data = json.dumps(data)
            self.command_pub.publish(msg)
            self.get_logger().info(f"Published decision: {data.get('action', 'None')}")

        except Exception as e:
            self.get_logger().error(f"Error during analysis: {e}")
        finally:
            self.processing = False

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
