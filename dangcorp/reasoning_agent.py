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

# Placeholder for API Key configuration
# In a real scenario, this would be a parameter or env var
API_KEY = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")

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
        self.latest_image = None
        self.processing = False

        # Configure Gemini
        self.model = None
        try:
            genai.configure(api_key=API_KEY)
            # Use system_instruction in constructor for persistent persona
            self.model = genai.GenerativeModel(
                'gemini-1.5-flash',
                system_instruction=(
                    "You are a safety robot. Analyze this image for [fire, weapon, gas, sparks]. "
                    "Return ONLY JSON: {'threat_detected': bool, 'type': str, 'action': str, 'confidence': float}."
                )
            )
            self.get_logger().info('Gemini configured successfully.')
        except Exception as e:
            self.get_logger().warn(f'Gemini configuration failed: {e}. Ensure GOOGLE_API_KEY is set.')

        self.get_logger().info('Reasoning Agent Node Started. Waiting for triggers...')

    def image_callback(self, msg):
        # Just store the latest image
        try:
            self.latest_image = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        except Exception as e:
            self.get_logger().error(f'Error receiving image: {str(e)}')

    def trigger_callback(self, msg):
        if not msg.data:
            return

        if self.processing:
            self.get_logger().info('Already processing a request. Skipping trigger.')
            return

        if self.latest_image is None:
            self.get_logger().warn('Trigger received but no image available yet.')
            return

        if not self.model:
            self.get_logger().warn('Gemini model not initialized. Skipping processing.')
            return

        self.processing = True
        try:
            # Prepare image for Gemini (needs PIL)
            # Convert BGR to RGB
            rgb_image = cv2.cvtColor(self.latest_image, cv2.COLOR_BGR2RGB)
            pil_img = PILImage.fromarray(rgb_image)

            # Consult Gemini
            response = self.consult_gemini(pil_img)

            if response:
                self.process_decision(response)
        except Exception as e:
            self.get_logger().error(f'Error during processing: {str(e)}')
        finally:
            self.processing = False

    def consult_gemini(self, image):
        self.get_logger().info('Consulting Gemini...')

        # System prompt is now handled in __init__ via system_instruction
        # We just pass the image here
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
        # Always publish the result so the behavior tree can proceed (even if no threat)
        # The behavior tree needs to know the consultation is done.

        if data.get('threat_detected'):
            self.get_logger().warn(f"THREAT DETECTED: {data['type']} (Confidence: {data['confidence']})")
        else:
            self.get_logger().info("No threat detected.")

        action_msg = String()
        action_msg.data = json.dumps(data)
        self.publisher_.publish(action_msg)
        self.get_logger().info(f"Published Result: {action_msg.data}")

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
