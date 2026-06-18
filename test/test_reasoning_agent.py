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
        # Ensure native mocked things so unittest.mock.patch doesn't fail
        self.get_logger = MagicMock(return_value=self.logger)
        self.declare_parameter = MagicMock()
        self.get_parameter = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def destroy_node(self):
        pass

    def get_clock(self):
        clock_mock = MagicMock()
        time_mock = MagicMock()
        time_mock.nanoseconds = int(10e9) # Just a big number

        # Explicitly configure __sub__ to return another Time mock
        def sub_mock(other):
            res = MagicMock()
            res.nanoseconds = time_mock.nanoseconds - other.nanoseconds
            return res
        time_mock.__sub__.side_effect = sub_mock

        clock_mock.now.return_value = time_mock
        return clock_mock

# Mock modules before importing target
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Need to mock both sensor_msgs and sensor_msgs.msg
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

# Set env var before importing
os.environ["GOOGLE_API_KEY"] = "mock_key"

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        self.agent = ReasoningAgent()
        self.agent.model = MagicMock()

    def tearDown(self):
        self.agent.destroy_node()

    def test_consult_gemini_success(self):
        # Mock Gemini response
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        self.agent.model.generate_content.return_value = mock_response

        # Test method
        result = self.agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_json_cleanup(self):
        # Mock Gemini response with markdown
        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}\n```'
        self.agent.model.generate_content.return_value = mock_response

        # Test method
        result = self.agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertIsInstance(result, dict)
        self.assertFalse(result['threat_detected'])

    def test_process_decision_threat(self):
        self.agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        self.agent.process_decision(data)

        # Verify publish called
        self.agent.publisher_.publish.assert_called_once()

        # Check the payload
        args, _ = self.agent.publisher_.publish.call_args
        msg = args[0]
        self.assertIn('spray', msg.data)

    def test_image_callback_no_trigger(self):
        self.agent._trigger_received = False
        msg = MagicMock()
        self.agent.image_callback(msg)
        # Should return early, executor should not be called
        self.assertFalse(self.agent._is_processing)

    @patch('dangcorp.reasoning_agent.concurrent.futures.ThreadPoolExecutor.submit')
    def test_image_callback_success(self, mock_submit):
        self.agent._trigger_received = True
        self.agent._is_processing = False

        # Make last_processed_time far in past to pass throttling
        old_time = MagicMock()
        old_time.nanoseconds = int(0)
        self.agent.last_processed_time = old_time

        msg = MagicMock()
        self.agent.image_callback(msg)

        # Check that processing flag is set and thread was submitted
        self.assertTrue(self.agent._is_processing)
        mock_submit.assert_called_once_with(self.agent.process_image_task, msg)

if __name__ == '__main__':
    unittest.main()
