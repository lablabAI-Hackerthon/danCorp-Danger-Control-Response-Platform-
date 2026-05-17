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
import threading
import concurrent.futures

# Placeholder for API Key configuration
# In a real scenario, this would be a parameter or env var
API_KEY = os.environ.get("GOOGLE_API_KEY")

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')
        if not API_KEY:
            self.get_logger().error("GOOGLE_API_KEY environment variable is missing!")
            raise ValueError("GOOGLE_API_KEY environment variable is required")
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

        self.trigger_received = False
        self.bridge = CvBridge()

        # Configure Gemini
        self.model = None
        genai.configure(api_key=API_KEY)
        self.model = genai.GenerativeModel('gemini-1.5-flash', generation_config={"response_mime_type": "application/json"})
        self.get_logger().info('Gemini configured successfully.')

        self.declare_parameter('min_interval', 1.0)
        self.min_interval = self.get_parameter('min_interval').value
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self.lock = threading.Lock()
        self._is_processing = False

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        if msg.data:
            self.get_logger().info('Received Gemini consult trigger.')
            self.trigger_received = True

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self.trigger_received:
            return

        current_time = self.get_clock().now()
        time_since_last = (current_time.nanoseconds - self.last_processed_time.nanoseconds) / 1e9

        if time_since_last < self.min_interval:
            return

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            with self.lock:
                if self._is_processing:
                    return
                self._is_processing = True

            self.last_processed_time = current_time
            self.trigger_received = False
            self.executor.submit(self._process_image_task, pil_img)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')

    def _process_image_task(self, pil_img):
        try:
            # Consult Gemini
            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)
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
