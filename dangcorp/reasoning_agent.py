import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
import cv2
import json
import os
import google.generativeai as genai
from PIL import Image as PILImage
import concurrent.futures
import threading
from std_msgs.msg import Bool

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Configure Gemini securely from environment variable
        self.api_key = os.environ["GOOGLE_API_KEY"]

        # Threading for async execution
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._is_processing = False
        self.lock = threading.Lock()

        # Throttling
        self.declare_parameter('min_interval', 1.0)
        self.min_interval = self.get_parameter('min_interval').get_parameter_value().double_value
        # Use a zero-initialized time so the first frame is processed
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        # Trigger subscription to run conditionally
        self._trigger_received = False
        self.trigger_sub = self.create_subscription(
            Bool,
            '/reasoning_trigger',
            self.trigger_callback,
            10
        )

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

    def trigger_callback(self, msg):
        if msg.data:
            self._trigger_received = True

    def image_callback(self, msg):
        if not self._trigger_received:
            return

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        current_time = self.get_clock().now()
        time_since_last = (current_time - self.last_processed_time).nanoseconds / 1e9

        if time_since_last < self.min_interval:
            # Throttled, drop frame
            return

        with self.lock:
            if self._is_processing:
                # Already processing a frame, drop
                return
            self._is_processing = True

        self.last_processed_time = current_time

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini async
            self.executor.submit(self._process_image_task, pil_img)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
            with self.lock:
                self._is_processing = False

    def _process_image_task(self, image):
        try:
            response = self.consult_gemini(image)
            if response:
                self.process_decision(response)
        finally:
            with self.lock:
                self._is_processing = False
            self._trigger_received = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        try:
            response = self.model.generate_content([system_prompt, image])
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
