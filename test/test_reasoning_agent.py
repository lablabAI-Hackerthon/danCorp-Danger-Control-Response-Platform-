import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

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

    def destroy_node(self):
        pass

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.value = 1.0
        return mock_param

    def get_clock(self):
        mock_clock = MagicMock()
        mock_time = MagicMock()
        mock_time.nanoseconds = int(2e9)
        mock_clock.now.return_value = mock_time
        return mock_clock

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

    @patch('dangcorp.reasoning_agent.CvBridge')
    def test_image_callback_throttle_and_trigger(self, MockBridge):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Isolate CvBridge
        agent.bridge = MockBridge()

        # Test 1: Trigger not received
        agent._trigger_received = False
        agent.image_callback(MagicMock())
        self.assertFalse(agent._is_processing)

        # Test 2: Trigger received, but last_processed_time too recent
        agent._trigger_received = True
        mock_recent_time = MagicMock()
        mock_recent_time.nanoseconds = int(1.5e9)
        agent.last_processed_time = mock_recent_time
        agent.image_callback(MagicMock())
        self.assertFalse(agent._is_processing)

        # Test 3: Trigger received, sufficient time elapsed
        agent._trigger_received = True
        mock_old_time = MagicMock()
        mock_old_time.nanoseconds = int(0)
        agent.last_processed_time = mock_old_time

        agent.executor_pool = MagicMock()
        agent.image_callback(MagicMock())

        # Processing flag should be set and executor called
        self.assertTrue(agent._is_processing)
        agent.executor_pool.submit.assert_called_once()

if __name__ == '__main__':
    unittest.main()
