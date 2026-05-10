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

        self.bridge = CvBridge()
        self.latest_image = None
        self._is_processing = False
        self.processing_lock = threading.Lock()

        # ThreadPoolExecutor for offloading Gemini API calls
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)

        # Retrieve API Key securely without hardcoded fallbacks
        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            error_msg = "GOOGLE_API_KEY environment variable is not set."
            self.get_logger().error(error_msg)
            raise ValueError(error_msg)

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=api_key)
            # Use raw JSON response mode
            self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            error_msg = f"Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is valid."
            self.get_logger().error(error_msg)
            raise ValueError(error_msg) from e

        # Subscriptions and Publishers
        self.image_subscription = self.create_subscription(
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

        self.get_logger().info('Reasoning Agent Node Started. Waiting for triggers...')

    def image_callback(self, msg):
        # Cache the latest image for processing when triggered
        self.latest_image = msg

    def trigger_callback(self, msg):
        if msg.data:
            with self.processing_lock:
                if self._is_processing:
                    self.get_logger().warn('Already processing an image. Ignoring trigger.')
                    return
                self._is_processing = True

            self.get_logger().info('Trigger received. Offloading processing to thread pool.')
            self.executor.submit(self.process_latest_image)

    def process_latest_image(self):
        try:
            if self.latest_image is None:
                self.get_logger().warn('No image received yet.')
                return

            if not self.model:
                self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
                return

            try:
                # Convert ROS Image to OpenCV image
                cv_image = self.bridge.imgmsg_to_cv2(self.latest_image, desired_encoding='bgr8')
            except Exception as e:
                self.get_logger().error(f'CvBridge conversion error: {str(e)}')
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
            with self.processing_lock:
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

            # Since response_mime_type is set to application/json, we get raw JSON
            sanitized_response = sanitize_log_input(text_response)
            self.get_logger().info(f"Gemini Raw Response: {sanitized_response}")

            return json.loads(text_response)
        except json.JSONDecodeError as e:
            self.get_logger().error(f"Failed to decode Gemini JSON response: {e}")
            return None
        except Exception as e:
            self.get_logger().error(f"Gemini API Error: {str(e)}")
            return None

    def process_decision(self, data):
        if data.get('threat_detected'):
            threat_type = sanitize_log_input(data.get('type'))
            action_taken = sanitize_log_input(data.get('action'))
            confidence = data.get('confidence')

            self.get_logger().warn(f"THREAT DETECTED: {threat_type} (Confidence: {confidence})")

            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)
            self.get_logger().info(f"Published Action: {action_taken}")
        else:
            self.get_logger().info("No threat detected.")

    def destroy_node(self):
        self.get_logger().info('Shutting down Reasoning Agent executor...')
        self.executor.shutdown(wait=True)
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    try:
        node = ReasoningAgent()
        rclpy.spin(node)
    except ValueError as e:
        print(f"Initialization Error: {e}")
    except KeyboardInterrupt:
        pass
    finally:
        if 'node' in locals():
            node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
