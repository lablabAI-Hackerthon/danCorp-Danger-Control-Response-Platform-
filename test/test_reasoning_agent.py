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

        # Setup clock mock
        self.clock_mock = MagicMock()
        self.time_mock = MagicMock()
        self.time_mock.nanoseconds = 0
        self.clock_mock.now.return_value = self.time_mock

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return self.clock_mock

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        param_mock = MagicMock()
        param_mock.value = "dummy"
        return param_mock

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

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        os.environ['GOOGLE_API_KEY'] = 'test_key'

    def test_init_no_api_key(self):
        del os.environ['GOOGLE_API_KEY']
        with self.assertRaises(ValueError):
            ReasoningAgent()
        os.environ['GOOGLE_API_KEY'] = 'test_key'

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
        # We can actually remove this test since we use response_mime_type
        # But we leave it as an explicit json load to show it parses raw JSON strings
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response returning pure JSON as configured
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}'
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

        # msg is an instance of std_msgs.msg.String (which is a Mock)
        # We check if data attribute was set.
        self.assertIn('spray', msg.data)

    def test_image_callback_no_model(self):
        agent = ReasoningAgent()
        agent.model = None
        agent.is_triggered = True

        agent.image_callback(MagicMock())
        agent.get_logger().warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_image_callback_exception(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.is_triggered = True

        # Advance the clock so time_diff_sec > min_process_interval
        # We replace the now() mock return to be a new object with nanoseconds set to 2e9
        new_time_mock = MagicMock()
        new_time_mock.nanoseconds = int(2.0 * 1e9) # 2 seconds later
        agent.clock_mock.now.return_value = new_time_mock

        agent.bridge.imgmsg_to_cv2.side_effect = Exception('Conversion failed')

        agent.image_callback(MagicMock())
        agent.get_logger().error.assert_called_with('Error processing image: Conversion failed')

if __name__ == '__main__':
    unittest.main()
