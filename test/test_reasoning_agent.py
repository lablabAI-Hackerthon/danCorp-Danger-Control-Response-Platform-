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
        return MagicMock()

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.get_parameter_value().double_value = 1.0
        return mock_param

    def get_clock(self):
        mock_clock = MagicMock()
        # Initial now() returns 0, subsequent return mock time
        mock_time = MagicMock()
        mock_time.nanoseconds = int(2e9)
        mock_clock.now.return_value = mock_time

        # We need __sub__ to work: return a time with nanoseconds
        def mock_sub(other):
            diff = MagicMock()
            diff.nanoseconds = int(2e9)
            return diff

        mock_time.__sub__.side_effect = mock_sub
        return mock_clock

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
sys.modules['rclpy.time'] = MagicMock()

# Mock ROS messages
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

# Required env var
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

        # msg is an instance of std_msgs.msg.String (which is a Mock)
        # We check if data attribute was set.
        self.assertIn('spray', msg.data)

    def test_image_callback_trigger_and_throttle(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.executor = MagicMock()

        # Test without trigger
        agent._trigger_received = False
        agent.image_callback(MagicMock())
        agent.executor.submit.assert_not_called()

        # Test with trigger but recently processed (mock clock returns large time, mock sub returns small diff)
        agent._trigger_received = True

        # Modify the mock clock to return a small diff
        mock_time = MagicMock()
        mock_time.nanoseconds = int(2e9)
        def mock_sub_small(other):
            diff = MagicMock()
            diff.nanoseconds = int(0.5e9) # 0.5s < 1.0s interval
            return diff
        mock_time.__sub__.side_effect = mock_sub_small
        agent.get_clock = MagicMock(return_value=MagicMock(now=MagicMock(return_value=mock_time)))

        agent.image_callback(MagicMock())
        agent.executor.submit.assert_not_called()

        # Test with trigger and enough time passed
        def mock_sub_large(other):
            diff = MagicMock()
            diff.nanoseconds = int(2e9) # 2.0s > 1.0s interval
            return diff
        mock_time.__sub__.side_effect = mock_sub_large
        agent.get_clock = MagicMock(return_value=MagicMock(now=MagicMock(return_value=mock_time)))

        agent.image_callback(MagicMock())
        agent.executor.submit.assert_called_once()

if __name__ == '__main__':
    unittest.main()
