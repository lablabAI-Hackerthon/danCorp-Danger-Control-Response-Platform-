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
from concurrent.futures import ThreadPoolExecutor

# In a real scenario, this would be a parameter or env var
# No fallback: force failure if not set
API_KEY = os.environ["GOOGLE_API_KEY"]

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Throttling configuration
        self.min_interval = 1.0 # 1 second between image processing
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)

        # Threading for non-blocking API calls
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.processing_lock = threading.Lock()
        self._is_processing = False

        # Subscription for the Behavior Tree trigger
        self.trigger_sub = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)
        self._trigger_received = False

        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)
        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=API_KEY)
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
            self.get_logger().info("Gemini trigger received from BT.")
            self._trigger_received = True

    def process_image_task(self, pil_img):
        try:
            # Consult Gemini
            response = self.consult_gemini(pil_img)
            if response:
                self.process_decision(response)
        finally:
            with self.processing_lock:
                self._is_processing = False

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self._trigger_received:
            # Skip if BT hasn't asked us to look
            return

        current_time = self.get_clock().now()

        # Throttling
        if (current_time - self.last_processed_time).nanoseconds < self.min_interval * 1e9:
            return

        with self.processing_lock:
            if self._is_processing:
                return # Skip frame if we're already processing one
            self._is_processing = True

        self.last_processed_time = current_time
        # Consume the trigger
        self._trigger_received = False

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Offload to thread to avoid blocking spin loop
            self.executor.submit(self.process_image_task, pil_img)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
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
