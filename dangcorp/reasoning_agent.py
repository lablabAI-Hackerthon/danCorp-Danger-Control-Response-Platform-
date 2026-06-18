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

# API Key MUST be present for security reasons
if "GOOGLE_API_KEY" not in os.environ:
    raise KeyError("GOOGLE_API_KEY environment variable is required but not set.")
API_KEY = os.environ["GOOGLE_API_KEY"]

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

        # Throttling and concurrency
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._is_processing = False
        self._processing_lock = threading.Lock()
        self._trigger_received = False
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)
        self.min_interval = 1.0 # 1 second throttling

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=API_KEY)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().error(f'Gemini configuration failed: {e}')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        if msg.data:
            self._trigger_received = True
            self.get_logger().info('Received trigger to consult Gemini.')

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self._trigger_received:
            return

        current_time = self.get_clock().now()
        time_since_last = current_time - self.last_processed_time
        # Convert nanoseconds to seconds for comparison
        if time_since_last.nanoseconds / 1e9 < self.min_interval:
            return

        with self._processing_lock:
            if self._is_processing:
                return
            self._is_processing = True

        self.last_processed_time = current_time
        # Offload to thread to prevent blocking the executor
        self.executor.submit(self.process_image_task, msg)

    def process_image_task(self, msg):
        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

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
            with self._processing_lock:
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
            # Still publish a command so the behavior tree can proceed if no threat
            action_msg = String()
            action_msg.data = json.dumps(data)
            self.publisher_.publish(action_msg)

    def destroy_node(self):
        self.executor.shutdown(wait=True)
        super().destroy_node()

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
