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

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        mock_param = MagicMock()
        if name == 'google_api_key':
            mock_param.get_parameter_value().string_value = os.environ.get("GOOGLE_API_KEY", "YOUR_API_KEY")
        return mock_param

    def get_clock(self):
        clock_mock = MagicMock()
        now_mock = MagicMock()
        now_mock.nanoseconds = 0
        clock_mock.now.return_value = now_mock
        return clock_mock

    def get_logger(self):
        return self.logger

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
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

# Now import the module under test inside tests to respect environment modifications

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
        os.environ['GOOGLE_API_KEY'] = 'test_key'

    def test_consult_gemini_success(self):
        from dangcorp.reasoning_agent import ReasoningAgent
        agent = ReasoningAgent()
        # Overwrite the model created in __init__ with a fresh mock we control
        agent.model = MagicMock()

        # Mock Gemini response (raw JSON string)
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_raw_json(self):
        from dangcorp.reasoning_agent import ReasoningAgent
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response (raw JSON string)
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertIsInstance(result, dict)
        self.assertFalse(result['threat_detected'])

    def test_process_decision_threat(self):
        from dangcorp.reasoning_agent import ReasoningAgent
        agent = ReasoningAgent()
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
        # Since String() is a Mock, msg is a Mock.
        # msg.data = ... sets the attribute.
        self.assertIn('spray', msg.data)

if __name__ == '__main__':
    unittest.main()