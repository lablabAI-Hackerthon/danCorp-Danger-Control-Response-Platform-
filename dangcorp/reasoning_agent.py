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

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            self.get_logger().error("GOOGLE_API_KEY environment variable is missing.")
            raise ValueError("GOOGLE_API_KEY environment variable is missing.")

        self.subscription = self.create_subscription(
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

        self.declare_parameter('min_interval', 1.0)
        self.min_interval = self.get_parameter('min_interval').value
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        self.trigger_active = False

        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.lock = threading.Lock()
        self._is_processing = False

        self.model = None
        try:
            genai.configure(api_key=api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

    def trigger_callback(self, msg):
        self.trigger_active = msg.data

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self.trigger_active:
            return

        current_time = self.get_clock().now()
        time_diff = (current_time.nanoseconds - self.last_processed_time.nanoseconds) / 1e9
        if time_diff < self.min_interval:
            return

        with self.lock:
            if self._is_processing:
                return
            self._is_processing = True

        self.last_processed_time = current_time

        try:
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'CvBridge conversion error: {str(e)}')
            with self.lock:
                self._is_processing = False
            return

        self.executor.submit(self._process_image_task, cv_image)

    def _process_image_task(self, cv_image):
        try:
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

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
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)

def main(args=None):
    rclpy.init(args=args)
    try:
        node = ReasoningAgent()
        rclpy.spin(node)
    except Exception as e:
        pass
    finally:
        if 'node' in locals():
            node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
