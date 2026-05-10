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

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Make sure both the base module and the .msg submodules are independently mocked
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

class TestReasoningAgent(unittest.TestCase):
    @patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"})
    def test_consult_gemini_success(self):
        # We import here so the os.environ patch is active during module load if needed,
        # but ReasoningAgent reads env vars in __init__
        from dangcorp.reasoning_agent import ReasoningAgent
        agent = ReasoningAgent()

        # Overwrite the model created in __init__ with a fresh mock we control
        agent.model = MagicMock()

        # Mock Gemini response returning raw JSON string (not markdown)
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    @patch.dict(os.environ, {"GOOGLE_API_KEY": ""})
    def test_missing_api_key_raises_error(self):
        from dangcorp.reasoning_agent import ReasoningAgent

        with self.assertRaises(ValueError) as context:
            ReasoningAgent()

        self.assertIn("GOOGLE_API_KEY environment variable is not set.", str(context.exception))

    @patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"})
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

        # Check if the data attribute was set.
        self.assertIn('spray', msg.data)

if __name__ == '__main__':
    unittest.main()
