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

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.declare_parameter('google_api_key', os.environ.get('GOOGLE_API_KEY', 'YOUR_API_KEY'))
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value

        self.last_process_time = None
        self.min_process_interval = 1.0  # seconds
        self.latest_image = None
        self.trigger_active = False

        # Configure Gemini
        self.model = None
        if not api_key or api_key == 'YOUR_API_KEY':
            self.get_logger().error('Gemini API key is missing or invalid. Ensure GOOGLE_API_KEY is set.')
        else:
            try:
                genai.configure(api_key=api_key)
                self.model = genai.GenerativeModel(
                    'gemini-1.5-flash',
                    generation_config={"response_mime_type": "application/json"}
                )
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().warn(f'Gemini configuration failed: {e}')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for triggers...')

    def trigger_callback(self, msg):
        if msg.data:
            self.trigger_active = True
            self.get_logger().info('Received trigger to consult Gemini.')

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        current_time = self.get_clock().now()
        if self.last_process_time:
            time_diff = (current_time.nanoseconds - self.last_process_time.nanoseconds) / 1e9
            if time_diff < self.min_process_interval:
                return

        self.last_process_time = current_time

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            self.latest_image = PILImage.fromarray(rgb_image)

            if self.trigger_active and self.latest_image:
                self.trigger_active = False # Reset trigger
                response = self.consult_gemini(self.latest_image)

                if response:
                    self.process_decision(response)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        system_prompt = "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."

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
