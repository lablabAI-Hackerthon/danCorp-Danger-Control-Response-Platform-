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

    def get_clock(self):
        return MagicMock()

    def declare_parameter(self, name, value):
        return MagicMock()

    def get_parameter(self, name):
        return MagicMock()

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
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

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        os.environ["GOOGLE_API_KEY"] = "DUMMY_KEY"
        from dangcorp.reasoning_agent import ReasoningAgent
        self.ReasoningAgent = ReasoningAgent

    def test_consult_gemini_success(self):
        agent = self.ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response (raw JSON because of generation_config)
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_json_cleanup(self):
        # We don't really do string cleanup anymore, but just test valid json parses well
        agent = self.ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response with valid JSON directly
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertIsInstance(result, dict)
        self.assertFalse(result['threat_detected'])

    def test_process_decision_threat(self):
        agent = self.ReasoningAgent()
        agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.process_decision(data)

        # Verify publish called
        agent.publisher_.publish.assert_called_once()

        args, _ = agent.publisher_.publish.call_args
        msg = args[0]
        self.assertIn('spray', msg.data)

    def test_image_callback_no_model(self):
        agent = self.ReasoningAgent()
        agent.model = None

        # Test method
        agent.image_callback(MagicMock())
        agent.get_logger().warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_image_callback_exception(self):
        agent = self.ReasoningAgent()
        agent.model = MagicMock()
        agent.is_triggered = True

        # Setup mock clock appropriately
        mock_clock = MagicMock()
        mock_time = MagicMock()
        mock_time.nanoseconds = 10000000000 # 10 seconds
        mock_clock.now.return_value = mock_time

        # Override agent.get_clock to return our mock clock
        agent.get_clock = MagicMock(return_value=mock_clock)

        # Set a proper mock for last_process_time
        agent.last_process_time = MagicMock()
        agent.last_process_time.nanoseconds = 0

        # Mock cv_bridge exception
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("Bridge Error")

        # Test method
        agent.image_callback(MagicMock())
        agent.get_logger().error.assert_called_with('Error processing image: Bridge Error')

if __name__ == '__main__':
    unittest.main()
