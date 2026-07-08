import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Create a custom MockTime to handle substractions during throttling tests
class MockTime:
    def __init__(self, nanoseconds=0):
        self.nanoseconds = nanoseconds
    def __sub__(self, other):
        return MockTime(nanoseconds=self.nanoseconds - other.nanoseconds)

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
        return MagicMock()

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.value = 1.0 # default min_interval
        return mock_param

    def get_clock(self):
        mock_clock = MagicMock()
        mock_clock.now.return_value = MockTime(nanoseconds=int(2e9)) # Return a mocked time
        return mock_clock

# Mock modules
sys.modules['rclpy'] = MagicMock()
# We need rclpy.node.Node to be our MockNode class
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Make sure we map Time so ReasonAgent uses MockTime
mock_rclpy_time = MagicMock()
mock_rclpy_time.Time = MockTime
sys.modules['rclpy.time'] = mock_rclpy_time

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

# Set up environment variables before importing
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
        # Since String() is a Mock, msg is a Mock.
        # msg.data = ... sets the attribute.
        self.assertIn('spray', msg.data)

    def test_throttling_logic(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Test executor offload bypass
        agent._trigger_received = True

        # Mock executor to just execute sync to verify states
        def mock_submit(fn, *args):
            fn(*args)

        agent.executor.submit = mock_submit

        # Reset internal mock flag for first test
        agent._is_processing = False

        # Ensure it works first time
        mock_msg = MagicMock()
        agent.last_processed_time = MockTime(nanoseconds=0)
        agent.image_callback(mock_msg)

        # Should now be false since it was processed and reset
        self.assertFalse(agent._is_processing)

        # Wait - _trigger_received should be False after first run
        self.assertFalse(agent._trigger_received)

        # Send again without trigger
        agent.image_callback(mock_msg)

        # If we re-trigger but no time has passed (we can mock clock)
        agent._trigger_received = True
        agent.last_processed_time = MockTime(nanoseconds=int(2e9)) # same as clock now

        agent.image_callback(mock_msg)

        # Should remain true as it should have been skipped due to throttling
        self.assertTrue(agent._trigger_received)

if __name__ == '__main__':
    unittest.main()
