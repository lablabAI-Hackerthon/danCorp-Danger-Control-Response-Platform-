import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String, Bool
from cv_bridge import CvBridge
import cv2
import json
import os
import threading
import concurrent.futures
import google.generativeai as genai
from PIL import Image as PILImage
from dangcorp.utils import sanitize_log_input

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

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

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.latest_image_msg = None

        # Thread safety
        self.lock = threading.Lock()
        self._is_processing = False
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        # API Key configuration
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error('GOOGLE_API_KEY is missing.')
            raise ValueError('GOOGLE_API_KEY environment variable is required.')

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel(
                'gemini-1.5-flash',
                generation_config={"response_mime_type": "application/json"}
            )
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}.')
            raise ValueError(f'Gemini configuration failed: {e}.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images and triggers...')

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

    def image_callback(self, msg):
        self.latest_image_msg = msg

    def trigger_callback(self, msg):
        if not msg.data:
            return

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        with self.lock:
            if self._is_processing:
                self.get_logger().info('Already processing an image. Ignoring trigger.')
                return
            if not self.latest_image_msg:
                self.get_logger().warn('No image received yet. Skipping processing.')
                return
            self._is_processing = True

        self.executor.submit(self._process_latest_image)

    def _process_latest_image(self):
        try:
            # Convert ROS Image to OpenCV image
            try:
                cv_image = self.bridge.imgmsg_to_cv2(self.latest_image_msg, desired_encoding='bgr8')
            except Exception as e:
                self.get_logger().error(f'cv_bridge error: {str(e)}')
                return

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
        finally:
            with self.lock:
                self._is_processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            response = self.model.generate_content([system_prompt, image])
            text_response = response.text

            sanitized_response = sanitize_log_input(text_response)
            self.get_logger().info(f"Gemini Raw Response: {sanitized_response}")

            return json.loads(text_response)
        except Exception as e:
            sanitized_error = sanitize_log_input(str(e))
            self.get_logger().error(f"Gemini API Error: {sanitized_error}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            threat_type = sanitize_log_input(str(data.get('type')))
            confidence = sanitize_log_input(str(data.get('confidence')))
            self.get_logger().warn(f"THREAT DETECTED: {threat_type} (Confidence: {confidence})")

            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)

            action_type = sanitize_log_input(str(data.get('action')))
            self.get_logger().info(f"Published Action: {action_type}")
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
