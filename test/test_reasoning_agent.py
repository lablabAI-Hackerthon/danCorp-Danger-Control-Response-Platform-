import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Pre-set API Key for tests to avoid KeyError on import
os.environ["GOOGLE_API_KEY"] = "mock_key"

class MockTime:
    def __init__(self, nanoseconds):
        self.nanoseconds = int(nanoseconds)
    def __sub__(self, other):
        return MockTime(self.nanoseconds - other.nanoseconds)

# Create a dummy Node class to inherit from
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.clock = MagicMock()
        self.clock.now.return_value = MockTime(0)

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        param = MagicMock()
        param.value = 1.0 # default min_interval
        return param

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return self.clock

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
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
        # Since String() is a Mock, msg is a Mock.
        # msg.data = ... sets the attribute.
        self.assertIn('spray', msg.data)

    def test_image_callback_throttling_and_trigger(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.executor = MagicMock()

        # Test 1: No trigger received -> Should skip
        agent._trigger_received = False
        agent.image_callback(MagicMock())
        agent.executor.submit.assert_not_called()

        # Test 2: Trigger received, but within min_interval -> Should skip
        agent._trigger_received = True
        agent.last_processed_time = MockTime(int(0.5e9)) # 0.5s ago
        agent.get_clock().now.return_value = MockTime(int(1e9)) # current time 1.0s (diff 0.5s < 1.0s)
        agent.image_callback(MagicMock())
        agent.executor.submit.assert_not_called()

        # Test 3: Trigger received, beyond min_interval -> Should execute
        agent._trigger_received = True
        agent.last_processed_time = MockTime(int(0)) # 0s
        agent.get_clock().now.return_value = MockTime(int(2e9)) # current time 2.0s
        agent.image_callback(MagicMock())
        agent.executor.submit.assert_called_once()

        # Trigger flag should be consumed
        self.assertFalse(agent._trigger_received)

    @patch('dangcorp.reasoning_agent.CvBridge')
    def test_image_callback_cv_bridge_error_handling(self, mock_bridge):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Bypass throttle and trigger
        agent._trigger_received = True
        agent.last_processed_time = MockTime(0)
        agent.get_clock().now.return_value = MockTime(int(2e9))

        # Mock bridge to throw error
        agent.bridge = MagicMock()
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("Bridge Error")

        # Execute (should catch exception and log)
        agent.image_callback(MagicMock())

        # _is_processing should be reset even on error
        self.assertFalse(agent._is_processing)

if __name__ == '__main__':
    unittest.main()
