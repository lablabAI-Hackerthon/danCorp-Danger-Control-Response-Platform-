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
# We need rclpy.node.Node to be our MockNode class
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Need to properly mock module hierarchy
mock_sensor_msgs = MagicMock()
sys.modules['sensor_msgs'] = mock_sensor_msgs
sys.modules['sensor_msgs.msg'] = MagicMock()

mock_std_msgs = MagicMock()
sys.modules['std_msgs'] = mock_std_msgs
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
        os.environ["GOOGLE_API_KEY"] = "test_api_key"
        self.agent = ReasoningAgent()
        # Reset logger mock between tests
        self.agent.get_logger().reset_mock()
        self.agent.model = MagicMock()

    def test_consult_gemini_success(self):
        # Mock Gemini response (native JSON mode returns raw string)
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        self.agent.model.generate_content.return_value = mock_response

        # Test method
        result = self.agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_json_cleanup(self):
        # Even with native JSON mode, sometimes Gemini returns markdown formatting.
        # Ensure that if it does, our code doesn't fail but logs it correctly.
        # Actually our current implementation does NOT remove it anymore, since response_mime_type handles it.
        # If markdown IS returned, json.loads will fail.
        # This test checks the failure is handled gracefully.
        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}\n```'
        self.agent.model.generate_content.return_value = mock_response

        # Test method
        result = self.agent.consult_gemini(MagicMock())

        # Should return None because json.loads will fail on '```json...'
        self.assertIsNone(result)
        self.agent.get_logger().error.assert_called()

    def test_process_decision_threat(self):
        self.agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        self.agent.process_decision(data)

        # Verify publish called
        self.agent.publisher_.publish.assert_called_once()

        # Check the payload
        args, _ = self.agent.publisher_.publish.call_args
        msg = args[0]

        # msg is an instance of std_msgs.msg.String (which is a Mock)
        self.assertIn('spray', msg.data)

    def test_init_fails_without_api_key(self):
        del os.environ["GOOGLE_API_KEY"]
        with self.assertRaises(ValueError):
            ReasoningAgent()

    def test_cv_bridge_error_handled(self):
        self.agent._trigger_active = True
        self.agent.bridge = MagicMock()
        self.agent.bridge.imgmsg_to_cv2.side_effect = Exception("Bridge Error")

        # Test callback handles exception without crashing
        self.agent.image_callback(MagicMock())

        self.agent.get_logger().error.assert_called_with('Error processing image: Bridge Error')

    def test_uninitialized_model_handled(self):
        self.agent._trigger_active = True
        self.agent.model = None

        # Test callback skips processing
        self.agent.image_callback(MagicMock())

        self.agent.get_logger().warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_destroy_node_shutdowns_executor(self):
        self.agent.executor = MagicMock()
        self.agent.destroy_node()
        self.agent.executor.shutdown.assert_called_with(wait=True)

if __name__ == '__main__':
    unittest.main()
