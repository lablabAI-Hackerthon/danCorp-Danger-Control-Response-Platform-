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
        self.clock = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def declare_parameter(self, name, default_value=None):
        return MagicMock()

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.value = 1.0  # min_interval default
        return mock_param

    def get_clock(self):
        return self.clock

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# Set GOOGLE_API_KEY for ReasoningAgent initialization
os.environ["GOOGLE_API_KEY"] = "mock_key"

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.time'] = MagicMock()
sys.modules['rclpy.time'].Time = MagicMock()

# We need rclpy.node.Node to be our MockNode class
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Need to explicitly mock both base and submodules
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

    def test_consult_gemini_json(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response (must be raw JSON string since we use response_mime_type)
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
        # Since String() is a Mock, msg is a Mock.
        # msg.data = ... sets the attribute.
        self.assertIn('spray', msg.data)

    def test_image_callback_throttling_and_trigger(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Explicitly set bridge for test isolation
        agent.bridge = MagicMock()

        # Mock time clock to return a specific time
        mock_time = MagicMock()
        mock_time.nanoseconds = int(2e9)  # 2 seconds
        agent.get_clock().now.return_value = mock_time

        # Test without trigger
        agent._trigger_received = False
        agent.image_callback(MagicMock())
        # Should not process image
        self.assertFalse(agent._is_processing)

        # Test with trigger but not enough time passed (throttling)
        agent._trigger_received = True
        agent.last_processed_time = MagicMock()
        agent.last_processed_time.nanoseconds = int(1.5e9)  # 1.5 seconds (0.5s diff)
        agent.image_callback(MagicMock())
        # Should not process image due to throttling
        self.assertFalse(agent._is_processing)

        # Test with trigger and enough time passed
        agent._trigger_received = True
        agent.last_processed_time = MagicMock()
        agent.last_processed_time.nanoseconds = int(0e9)  # 0 seconds (2s diff)

        # Instead of actually running the thread executor which introduces race conditions in testing,
        # we can just mock out the executor's submit method.
        agent.executor = MagicMock()

        agent.image_callback(MagicMock())

        # Check that executor submit was called
        agent.executor.submit.assert_called_once()
        self.assertFalse(agent._trigger_received)  # Trigger should be reset
        self.assertEqual(agent.last_processed_time, mock_time)

if __name__ == '__main__':
    unittest.main()
