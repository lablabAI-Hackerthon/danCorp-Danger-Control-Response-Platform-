import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Ensure environment variable is set for tests that need it
os.environ['GOOGLE_API_KEY'] = 'test_key'

# Create a dummy Node class to inherit from
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.params = {}
        self.clock = MagicMock()

        # Mocking time for rate limiter
        class MockTime:
            def __init__(self, ns=0):
                self.nanoseconds = ns
        self.clock.now.return_value = MockTime()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return self.clock

    def declare_parameter(self, name, value):
        class ParamWrapper:
            def __init__(self, val):
                self.val = val
            def get_parameter_value(self):
                class ValueWrapper:
                    def __init__(self, v):
                        self.string_value = v
                return ValueWrapper(self.val)
        self.params[name] = ParamWrapper(value)

    def get_parameter(self, name):
        return self.params.get(name)

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['sensor_msgs.msg'] = MagicMock()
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
        # Set dummy key for instantiation
        os.environ['GOOGLE_API_KEY'] = 'dummy_key'

    def test_consult_gemini_success(self):
        agent = ReasoningAgent()
        # Overwrite the model created in __init__ with a fresh mock we control
        agent.model = MagicMock()

        # Mock Gemini response natively as raw JSON string
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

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
        self.assertIn('spray', msg.data)

    def test_image_callback_no_model(self):
        agent = ReasoningAgent()
        agent.model = None

        agent.image_callback(MagicMock())
        agent.logger.warn.assert_called_with('Gemini model not initialized. Skipping image processing.')

    def test_image_callback_exception(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Make the time difference large enough to pass rate limiter
        class MockTime1:
            def __init__(self):
                self.nanoseconds = int(2e9)
        agent.get_clock().now.return_value = MockTime1()

        # Cause exception in CvBridge
        agent.bridge.imgmsg_to_cv2.side_effect = Exception("OpenCV Error")

        agent.image_callback(MagicMock())
        agent.logger.error.assert_called_with('Error processing image: OpenCV Error')

if __name__ == '__main__':
    unittest.main()
