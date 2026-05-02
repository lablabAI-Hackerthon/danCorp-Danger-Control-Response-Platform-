import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Create a dummy Node class to inherit from
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.clock = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return self.clock

    def declare_parameter(self, name, default_value):
        pass

    def get_parameter(self, name):
        return MagicMock()

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
# We need rclpy.node.Node to be our MockNode class
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        # Set environment variable before importing to avoid ValueError
        os.environ['GOOGLE_API_KEY'] = 'test_key'

        # Now import the module under test locally
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
        from dangcorp.reasoning_agent import ReasoningAgent
        self.ReasoningAgent = ReasoningAgent

    def tearDown(self):
        if 'GOOGLE_API_KEY' in os.environ:
            del os.environ['GOOGLE_API_KEY']

    def test_consult_gemini_success(self):
        agent = self.ReasoningAgent()
        # Overwrite the model created in __init__ with a fresh mock we control
        agent.model = MagicMock()

        # Mock Gemini response natively as raw JSON string per mime type
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_process_decision_threat(self):
        agent = self.ReasoningAgent()
        agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.process_decision(data)

        # Verify publish called
        agent.publisher_.publish.assert_called_once()

        # Check the payload
        args, _ = agent.publisher_.publish.call_args
        msg = args[0]

        # msg is an instance of std_msgs.msg.String (which is a Mock)
        # We check if data attribute was set.
        self.assertIn('spray', msg.data)

    def test_image_callback_no_model(self):
        agent = self.ReasoningAgent()
        agent.is_triggered = True
        agent.model = None

        # Mock time
        mock_now = MagicMock()
        mock_now.nanoseconds = int(2e9)
        agent.get_clock().now.return_value = mock_now

        agent.image_callback(MagicMock())
        agent.get_logger().warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_image_callback_exception(self):
        agent = self.ReasoningAgent()
        agent.is_triggered = True
        agent.model = MagicMock()

        # Mock time
        mock_now = MagicMock()
        mock_now.nanoseconds = int(2e9)
        agent.get_clock().now.return_value = mock_now

        # Trigger exception
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("Conversion Error")

        agent.image_callback(MagicMock())
        agent.get_logger().error.assert_called_with('Error processing image: Conversion Error')

if __name__ == '__main__':
    unittest.main()
