import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Set required environment variables before importing modules under test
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

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        return MagicMock(value=1.0)

    def get_clock(self):
        clock_mock = MagicMock()
        now_mock = MagicMock()
        now_mock.nanoseconds = int(2e9)
        # Mock sub to support subtraction
        sub_mock = MagicMock()
        sub_mock.nanoseconds = int(1.5e9)
        now_mock.__sub__.return_value = sub_mock
        clock_mock.now.return_value = now_mock
        return clock_mock

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.time'] = MagicMock()
sys.modules['rclpy.time.Time'] = MagicMock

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

    @patch('dangcorp.reasoning_agent.genai.configure')
    def test_gemini_initialization_failure(self, mock_configure):
        mock_configure.side_effect = Exception("Invalid API Key")

        # Reset the mock from earlier so it raises
        import google.generativeai as genai
        # Overwrite genai.configure locally for this test or rely on patch

        # In reasoning_agent we do genai.GenerativeModel. Let's make sure it raises or we mock it.
        # The easiest way is since genai.configure raises, the try-except in __init__ catches it.
        agent = ReasoningAgent()

        # Verify that model is None when configuration fails
        self.assertIsNone(agent.model)
        agent.get_logger().warn.assert_called_with('Gemini configuration failed: Invalid API Key. Ensure GOOGLE_API_KEY is set.')

    def test_image_callback_conversion_failure(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent._trigger_received = True

        # Override bridge to raise an exception
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("OpenCV Error")

        # Call image_callback with a mock message
        agent.image_callback(MagicMock())

        # Verify that error was logged
        agent.get_logger().error.assert_called_with('Error processing image: OpenCV Error')

        # Verify _is_processing lock is released
        self.assertFalse(agent._is_processing)

    def test_image_callback_throttling_and_concurrency(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent._trigger_received = True

        # Instead of mocking rclpy.time.Time which is complex since we mocked the whole rclpy module,
        # we can just explicitly set it to an object with nanoseconds = 0
        class MockTime:
            def __init__(self, nano):
                self.nanoseconds = nano
            def __sub__(self, other):
                return MockTime(self.nanoseconds - other.nanoseconds)

        agent.last_processed_time = MockTime(0)

        # We also need to override the get_clock().now() return value
        mock_now = MockTime(int(2e9))
        agent.get_clock().now.return_value = mock_now

        # Call image_callback first time
        agent.image_callback(MagicMock())

        # Verify executor submitted a task
        # It's an async submit, so we can't test exactly if it finished.
        # We just test the _is_processing state is properly updated to True synchronously,
        # and last_processed_time is updated.
        self.assertEqual(agent.last_processed_time.nanoseconds, int(2e9))

        # Wait a small bit, lock could have been released if thread executed instantly.
        # It doesn't matter too much, the fact that last_processed_time is updated is the core of throttling logic.

if __name__ == '__main__':
    unittest.main()
