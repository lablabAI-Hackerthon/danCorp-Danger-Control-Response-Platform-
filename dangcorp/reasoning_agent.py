import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image
from std_msgs.msg import String
from cv_bridge import CvBridge
import cv2
from std_msgs.msg import Bool
import json
import os
import threading
import google.generativeai as genai
from PIL import Image as PILImage

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')
        self.declare_parameter('google_api_key', os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY"))
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value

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

        self.model = None
        self.triggered = False
        self.processing = False
        self.lock = threading.Lock()

        # Configure Gemini
        if not api_key or api_key == "YOUR_API_KEY":
            self.get_logger().error('Missing GOOGLE_API_KEY. Skipping Gemini initialization.')
        else:
            try:
                genai.configure(api_key=api_key)
                system_instruction = (
                    "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                    "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
                )
                self.model = genai.GenerativeModel(
                    'gemini-1.5-flash',
                    system_instruction=system_instruction,
                    generation_config={"response_mime_type": "application/json"}
                )
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().error(f'Gemini config failed: {e}')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for images...')

    def trigger_callback(self, msg):
        if msg.data:
            with self.lock:
                self.triggered = True
                self.get_logger().info('Trigger received. Waiting for next image...')

    def image_callback(self, msg):
        with self.lock:
            if not self.triggered or self.processing:
                return
            self.processing = True
            self.triggered = False

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            self.reset_state()
            return

        try:
            # Convert ROS Image to OpenCV image
            cv_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')

            # Prepare image for Gemini (needs PIL or bytes)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(cv_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Offload to background thread
            threading.Thread(target=self.consult_gemini_thread, args=(pil_img,)).start()

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
            self.reset_state()

    def consult_gemini_thread(self, image):
        response = self.consult_gemini(image)
        if response:
            self.process_decision(response)
        self.reset_state()

    def reset_state(self):
        with self.lock:
            self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        try:
            response = self.model.generate_content([image])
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
