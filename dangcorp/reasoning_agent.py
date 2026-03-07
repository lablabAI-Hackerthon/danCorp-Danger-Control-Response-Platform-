import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
import cv2
import json
import os
import threading
import google.generativeai as genai
from PIL import Image as PILImage
from std_msgs.msg import Bool

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Declare parameter for API key
        self.declare_parameter('google_api_key', '')
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value
        if not api_key:
            api_key = os.environ.get("GOOGLE_API_KEY", "")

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

        self.processing = False
        self.processing_lock = threading.Lock()
        self.gemini_trigger = False

        system_prompt = (
            "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
            "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
        )

        # Configure Gemini
        self.model = None
        try:
            if api_key:
                genai.configure(api_key=api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash', system_instruction=system_prompt)
                self.get_logger().info('Gemini configured successfully.')
            else:
                self.get_logger().warn('No API key provided. Gemini model not initialized.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        if msg.data:
            self.gemini_trigger = True

    def image_callback(self, msg):
        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        if not self.gemini_trigger:
            return

        with self.processing_lock:
            if self.processing:
                return
            self.processing = True
            self.gemini_trigger = False # Reset trigger

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Process in background thread
            thread = threading.Thread(target=self._process_image_thread, args=(pil_img,))
            thread.start()

        except Exception as e:
            self.get_logger().error(f'Error starting image processing thread: {str(e)}')
            with self.processing_lock:
                self.processing = False

    def _process_image_thread(self, image):
        try:
            response = self.consult_gemini(image)
            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error in processing thread: {str(e)}')
        finally:
            with self.processing_lock:
                self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        try:
            response = self.model.generate_content([image])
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
