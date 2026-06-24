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

class ReasoningAgent(Node):
    def __init__(self):
        super().__init__('reasoning_agent')

        # Subscriber for Camera Images (Continuous)
        self.image_sub = self.create_subscription(
            Image,
            '/camera/image_raw',
            self.image_callback,
            10)

        # Subscriber for Analysis Trigger
        self.trigger_sub = self.create_subscription(
            Bool,
            '/consult_gemini_trigger',
            self.trigger_callback,
            10)

        self.publisher_ = self.create_publisher(String, '/robot/command', 10)
        self.bridge = CvBridge()
        self.latest_image = None
        self.processing = False

        # Configure Gemini
        # Priority: ROS Parameter > Environment Variable
        self.declare_parameter('google_api_key', '')
        api_key = self.get_parameter('google_api_key').get_parameter_value().string_value

        if not api_key:
            api_key = os.environ.get("GOOGLE_API_KEY", "")

        self.model = None
        if api_key:
            try:
                genai.configure(api_key=api_key)
                self.model = genai.GenerativeModel('gemini-1.5-flash')
                self.get_logger().info('Gemini configured successfully.')
            except Exception as e:
                self.get_logger().warn(f'Gemini configuration failed: {e}.')
        else:
            self.get_logger().warn('No Google API Key found (Parameter or Env Var). Gemini features disabled.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for trigger...')

    def image_callback(self, msg):
        """Just store the latest image."""
        try:
            self.latest_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'Error converting image: {e}')

    def trigger_callback(self, msg):
        """Trigger analysis if requested."""
        if not msg.data:
            return

        if self.processing:
            self.get_logger().warn("Already processing an image, skipping trigger.")
            return

        if self.latest_image is None:
            self.get_logger().warn("No image received yet. Cannot consult Gemini.")
            return

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping image processing.')
            return

        self.processing = True
        try:
            # Prepare image for Gemini (needs PIL)
            rgb_image = cv2.cvtColor(self.latest_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini
            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)

        except Exception as e:
            self.get_logger().error(f'Error processing image: {str(e)}')
        finally:
            self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        # Exact system prompt as requested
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
        # Always publish the decision so other nodes know what happened
        action_msg = String()
        action_msg.data = json.dumps(data)
        self.publisher_.publish(action_msg)

        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data['type']} (Confidence: {data['confidence']})")
            self.get_logger().info(f"Published Action: {data['action']}")
        else:
            self.get_logger().info("No threat detected. Resuming patrol.")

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
