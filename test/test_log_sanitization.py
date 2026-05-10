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
        param_mock = MagicMock()
        param_mock.get_parameter_value().string_value = ''
        return param_mock

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Need to make sure both the module and the submodule are mocked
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

# Now import the modules under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.utils import sanitize_log_input

class TestLogSanitization(unittest.TestCase):
    def test_sanitize_log_input(self):
        self.assertEqual(sanitize_log_input("hello\nworld"), "hello world")
        self.assertEqual(sanitize_log_input("alert\r\nfire"), "alert  fire")
        self.assertEqual(sanitize_log_input(None), "")
        self.assertEqual(sanitize_log_input(123), "123")

    @patch.dict(os.environ, {"GOOGLE_API_KEY": "test_key"})
    def test_reasoning_agent_sanitization(self):
        from dangcorp.reasoning_agent import ReasoningAgent
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.publisher_ = MagicMock()

        # Simulate processing decision
        malicious_data = {
            "threat_detected": True,
            "type": "fire\nintrusion",
            "action": "spray\rwater",
            "confidence": 0.99
        }

        agent.process_decision(malicious_data)

        # Check logs for sanitization
        agent.get_logger().warn.assert_called_with("THREAT DETECTED: fire intrusion (Confidence: 0.99)")
        agent.get_logger().info.assert_any_call("Published Action: spray water")

    def test_action_controller_sanitization(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()

        controller.execute_action("spray\nwater", "fire\r!")

        controller.get_logger().info.assert_any_call("EXECUTING ACTION: spray water for threat: fire !")

    @patch('dangcorp.cloud_reporter.CloudReporter.declare_parameter', create=True)
    def test_cloud_reporter_sanitization(self, mock_declare_parameter):
        from dangcorp.cloud_reporter import CloudReporter

        reporter = CloudReporter()

        # Prevent actual HTTP call
        reporter.send_twilio_sms = MagicMock()

        malicious_data = {
            "type": "intruder\nalert",
            "action": "lock\rdoors"
        }

        reporter.send_alert(malicious_data)

        reporter.get_logger().warn.assert_any_call("Message: Threat detected: intruder alert. Action taken: lock doors.")

if __name__ == '__main__':
    unittest.main()
