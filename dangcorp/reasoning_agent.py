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
        self.subscription = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        self.trigger_subscription = self.create_subscription(
            Bool,
            '/reasoning_trigger',
            self.trigger_callback,
            10)

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()

        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._is_processing = False
        self._trigger_received = False
        self.last_processed_time = rclpy.time.Time(nanoseconds=0)
        self.min_interval = 1.0 # 1.0 second minimum interval
        self.processing_lock = threading.Lock()

        # Configure Gemini
        self.model = None
        try:
            self.api_key = os.environ["GOOGLE_API_KEY"]
            genai.configure(api_key=self.api_key)
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.get_logger().info('Gemini configured successfully.')
        except KeyError:
            self.get_logger().error('GOOGLE_API_KEY environment variable not found.')
            raise
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        if msg.data:
            self.get_logger().info('Trigger received. Next image frame will be processed.')
            self._trigger_received = True

    def process_decision_async(self, cv_image):
        try:
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error in async processing: {str(e)}')
        finally:
            with self.processing_lock:
                self._is_processing = False

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self._trigger_received:
            return

        current_time = self.get_clock().now()

        # Check throttling using nanoseconds diff converted to seconds
        time_diff_ns = current_time.nanoseconds - self.last_processed_time.nanoseconds
        time_diff_s = time_diff_ns / 1e9

        if time_diff_s < self.min_interval:
            return

        with self.processing_lock:
            if self._is_processing:
                return
            self._is_processing = True

        try:
            self.last_processed_time = current_time
            self._trigger_received = False
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            self.executor.submit(self.process_decision_async, cv_image)
        except Exception as e:
            self.get_logger().error(f'Error preparing image for processing: {str(e)}')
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
