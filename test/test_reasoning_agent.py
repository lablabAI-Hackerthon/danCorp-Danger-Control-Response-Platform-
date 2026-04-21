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

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

    def declare_parameter(self, name, default):
        pass

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.value = os.environ.get(name.upper(), "fake_key")
        return mock_param

    def get_clock(self):
        clock_mock = MagicMock()
        clock_mock.now.return_value.nanoseconds = 0
        return clock_mock

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['sensor_msgs'] = MagicMock()
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        os.environ['GOOGLE_API_KEY'] = 'fake_key'

    def test_consult_gemini_success(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response (native JSON string)
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_process_decision_threat(self):
        agent = ReasoningAgent()
        agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.process_decision(data)

        # Verify publish called
        agent.publisher_.publish.assert_called_once()
        args, _ = agent.publisher_.publish.call_args
        msg = args[0]
        self.assertIn('spray', msg.data)

    def test_image_callback_no_model(self):
        agent = ReasoningAgent()
        agent.model = None
        agent.image_callback(MagicMock())
        agent.get_logger().warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_image_callback_exception(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        # Ensure rate limit doesn't block it
        agent.last_process_time = None
        agent.bridge.imgmsg_to_cv2 = MagicMock(side_effect=Exception("Conversion Error"))
        agent.image_callback(MagicMock())

        # Verify that error logger was called due to the exception
        agent.get_logger().error.assert_called()

if __name__ == '__main__':
    unittest.main()
