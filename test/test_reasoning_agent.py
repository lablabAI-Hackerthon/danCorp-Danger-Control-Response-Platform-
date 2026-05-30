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

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        param_mock = MagicMock()
        param_mock.value = 1.0
        return param_mock

    def get_clock(self):
        clock_mock = MagicMock()
        time_mock = MagicMock()
        time_mock.nanoseconds = 0
        clock_mock.now.return_value = time_mock
        return clock_mock

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.time'] = MagicMock()
# We need rclpy.node.Node to be our MockNode class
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

os.environ["GOOGLE_API_KEY"] = "mock_key"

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

    def test_consult_gemini_json_parsing(self):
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

    def test_image_callback_bridge_error(self):
        agent = ReasoningAgent()

        # Override get_clock to simulate time passing for the throttle
        clock_mock = MagicMock()
        time_mock = MagicMock()
        time_mock.nanoseconds = int(2e9) # 2 seconds
        clock_mock.now.return_value = time_mock
        agent.get_clock = MagicMock(return_value=clock_mock)
        agent.last_processed_time = MagicMock()
        agent.last_processed_time.nanoseconds = 0
        agent._trigger_received = True

        # Mock bridge to throw an error
        agent.bridge = MagicMock()
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("Bridge error")

        # Call method
        agent.image_callback(MagicMock())

        # Verify logger was called with error
        agent.get_logger().error.assert_called_with('Error processing image: Bridge error')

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
        # Since String() is a Mock, msg is a Mock.
        # msg.data = ... sets the attribute.
        self.assertIn('spray', msg.data)

if __name__ == '__main__':
    unittest.main()
