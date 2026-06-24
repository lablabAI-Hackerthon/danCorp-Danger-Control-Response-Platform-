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

        # Priority for API Key: Parameter -> Environment Variable
        self.declare_parameter('google_api_key', '')
        param_api_key = self.get_parameter('google_api_key').value

        api_key = param_api_key if param_api_key else API_KEY

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        self.trigger_subscription = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()
        self.latest_image = None
        self.processing = False

        # Configure Gemini
        self.model = None
        if api_key and api_key != "YOUR_API_KEY":
            try:
                genai.configure(api_key=api_key)

                system_prompt = (
                    "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                    "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
                )
                self.model = genai.GenerativeModel('gemini-1.5-flash', system_instruction=system_prompt)

                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().warn(f'Gemini configuration failed: {e}.')
        else:
            self.get_logger().warn('GOOGLE_API_KEY not found in parameters or environment.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for trigger...')

    def image_callback(self, msg):
        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            self.latest_image = PILImage.fromarray(rgb_image)
        except Exception as e:
            self.get_logger().error(f'Error converting image: {str(e)}')

    def trigger_callback(self, msg):
        if not msg.data:
            return

        if self.processing:
            self.get_logger().warn('Already processing an image. Skipping request.')
            return

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Cannot process.')
            return

        if not self.latest_image:
            self.get_logger().warn('No image received yet. Cannot process.')
            return

        self.processing = True
        self.get_logger().info('Trigger received. Processing latest image...')

        try:
            response = self.consult_gemini(self.latest_image)
            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error during processing: {str(e)}')
        finally:
            self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        try:
            response = self.model.generate_content(image)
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
