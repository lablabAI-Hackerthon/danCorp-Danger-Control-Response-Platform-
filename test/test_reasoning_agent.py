import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

os.environ["GOOGLE_API_KEY"] = "mock_key"

class MockTime:
    def __init__(self, nanoseconds=0):
        self.nanoseconds = int(nanoseconds)
    def __sub__(self, other):
        if not isinstance(other, MockTime):
            raise TypeError("unsupported operand type(s) for -")
        return MockTime(nanoseconds=self.nanoseconds - other.nanoseconds)

class MockClock:
    def __init__(self):
        self.now_time = MockTime(nanoseconds=0)
    def now(self):
        return self.now_time

class MockParameter:
    def __init__(self, value):
        self.value = value

class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.clock = MockClock()
        self.parameters = {}

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return self.clock

    def declare_parameter(self, name, value):
        self.parameters[name] = value

    def get_parameter(self, name):
        return MockParameter(self.parameters.get(name, 1.0))

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.time'] = MagicMock()
sys.modules['rclpy.time'].Time = MockTime

mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# We must independently mock base and .msg submodule for ROS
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

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def test_consult_gemini_success(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_json_cleanup(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}\n```'
        agent.model.generate_content.return_value = mock_response

        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertIsInstance(result, dict)
        self.assertFalse(result['threat_detected'])

    def test_process_decision_threat(self):
        agent = ReasoningAgent()
        agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.process_decision(data)

        agent.publisher_.publish.assert_called_once()
        args, _ = agent.publisher_.publish.call_args
        msg = args[0]
        self.assertIn('spray', msg.data)

    @patch('dangcorp.reasoning_agent.CvBridge')
    def test_image_callback_bridge_error_handling(self, mock_bridge):
        agent = ReasoningAgent()
        agent.bridge = mock_bridge()
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("Conversion error")
        agent.model = MagicMock()
        agent.last_processed_time = MockTime(nanoseconds=0)
        agent.get_clock().now_time = MockTime(nanoseconds=int(2e9)) # 2 seconds later

        # Manually un-flag processing
        agent._is_processing = False

        # Calling image callback, error handled gracefully and logged
        agent.image_callback(MagicMock())
        agent.logger.error.assert_called()
        self.assertFalse(agent._is_processing)

if __name__ == '__main__':
    unittest.main()
