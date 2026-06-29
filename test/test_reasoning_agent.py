import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Set GOOGLE_API_KEY before anything else
os.environ["GOOGLE_API_KEY"] = "mock_key"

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
        clock_mock = MagicMock()
        time_mock = MockTime(nanoseconds=int(2e9))  # Something large enough to bypass throttling
        clock_mock.now.return_value = time_mock
        return clock_mock

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        param_mock = MagicMock()
        param_mock.get_parameter_value().double_value = 1.0
        return param_mock

    def destroy_node(self):
        pass

class MockTime:
    def __init__(self, nanoseconds=0):
        self.nanoseconds = nanoseconds
    def __sub__(self, other):
        return MockTime(self.nanoseconds - other.nanoseconds)

# Mock modules
mock_rclpy = MagicMock()
mock_rclpy.time.Time = MockTime
sys.modules['rclpy'] = mock_rclpy
sys.modules['rclpy.time'] = MagicMock()
sys.modules['rclpy.time'].Time = MockTime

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
        agent.destroy_node()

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
        agent.destroy_node()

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
        agent.destroy_node()

    @patch('dangcorp.reasoning_agent.CvBridge')
    def test_image_callback_bridge_error(self, mock_bridge):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent._trigger_received = True

        # Override bridge with a mocked one that throws
        agent.bridge = mock_bridge.return_value
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("Mocked conversion error")

        # Call image_callback, which should gracefully handle error
        agent.image_callback(MagicMock())

        # Ensure lock was released
        self.assertFalse(agent._is_processing)
        agent.destroy_node()

if __name__ == '__main__':
    unittest.main()
