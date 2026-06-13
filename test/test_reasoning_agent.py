import unittest
from unittest.mock import MagicMock, patch, ANY
import json
import sys
import os

# Create a dummy Node class to inherit from
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.parameters = {}
        self.mock_clock = MagicMock()
        # Ensure clock nanoseconds return an integer to avoid TypeErrors in math
        time_mock = MagicMock()
        time_mock.nanoseconds = int(2e9)
        time_mock.__sub__.return_value = MagicMock(nanoseconds=int(2e9))
        self.mock_clock.now.return_value = time_mock

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def declare_parameter(self, name, value):
        self.parameters[name] = value

    def get_parameter(self, name):
        param_mock = MagicMock()
        param_mock.value = float(self.parameters.get(name, 1.0))
        return param_mock

    def get_clock(self):
        return self.mock_clock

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

os.environ["GOOGLE_API_KEY"] = "MOCK_KEY"

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def test_consult_gemini_success(self):
        agent = ReasoningAgent()
        # Overwrite the model created in __init__ with a fresh mock we control
        agent.model = MagicMock()

        # Mock Gemini response
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_json_cleanup(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response with markdown
        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}\n```'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertIsInstance(result, dict)
        self.assertFalse(result['threat_detected'])

    def test_process_decision_threat(self):
        agent = ReasoningAgent()
        agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.process_decision(data)

        # Verify publish called
        agent.publisher_.publish.assert_called_once()

        # Check the payload
        args, _ = agent.publisher_.publish.call_args
        msg = args[0]

        self.assertIn('spray', msg.data)

    def test_image_callback_uninitialized_model(self):
        agent = ReasoningAgent()
        agent.model = None

        agent.image_callback(MagicMock())
        agent.logger.warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_image_callback_processing_offloaded_and_throttling(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.executor = MagicMock()

        msg = MagicMock()

        # Test 1: Should not process if trigger not received
        agent._trigger_received = False
        agent.image_callback(msg)
        agent.executor.submit.assert_not_called()

        # Test 2: Should process if trigger received and min interval passed
        agent._trigger_received = True
        agent._is_processing = False
        agent.last_processed_time.nanoseconds = 0 # Ensure diff > 1.0

        agent.image_callback(msg)
        agent.executor.submit.assert_called_once()
        self.assertTrue(agent._is_processing)

        # Test 3: Should not process if currently processing
        agent.executor.submit.reset_mock()
        agent.image_callback(msg)
        agent.executor.submit.assert_not_called()

if __name__ == '__main__':
    unittest.main()
