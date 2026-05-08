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
import concurrent.futures
import threading
from dangcorp.utils import sanitize_log_input

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Enforce strict API key validation
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            error_msg = "GOOGLE_API_KEY environment variable is missing."
            self.get_logger().error(error_msg)
            raise ValueError(error_msg)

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
        self._trigger_active = False

        # Configure Gemini
        self.model = None
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(
            'gemini-1.5-flash',
            generation_config={"response_mime_type": "application/json"}
        )
        self.get_logger().info('Gemini configured successfully.')

        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._is_processing = False
        self._lock = threading.Lock()

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        self._trigger_active = msg.data

    def image_callback(self, msg):
        if not self._trigger_active:
            return

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        with self._lock:
            if self._is_processing:
                return
            self._is_processing = True

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            self.executor.submit(self.process_image_async, pil_img)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {sanitize_log_input(str(e))}')
            with self._lock:
                self._is_processing = False

    def process_image_async(self, pil_img):
        try:
            response = self.consult_gemini(pil_img)
            if response:
                self.process_decision(response)
        finally:
            with self._lock:
                self._is_processing = False
                self._trigger_active = False # Reset trigger after processing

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
            self.get_logger().error(f"Gemini API Error: {sanitize_log_input(str(e))}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            threat_type = sanitize_log_input(data.get('type', 'Unknown'))
            confidence = sanitize_log_input(str(data.get('confidence', 'Unknown')))
            action = sanitize_log_input(data.get('action', 'Unknown'))

            self.get_logger().warn(f"THREAT DETECTED: {threat_type} (Confidence: {confidence})")

            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
            self.get_logger().info(f"Published Action: {action}")
        else:
            self.get_logger().info("No threat detected.")

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    try:
        node = ReasoningAgent()
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Failed to start ReasoningAgent: {e}")
    finally:
        if 'node' in locals():
            node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
