import unittest
import sys
import os
from unittest.mock import MagicMock, patch
from std_msgs.msg import String

# Setup the paths
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

# Mock rclpy and std_msgs before importing nodes
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()

class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.parameters = {}

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

    def declare_parameter(self, name, default_value):
        pass

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.value = self.parameters.get(name, "")
        return mock_param

mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

# Need to set api key for ReasoningAgent not to fail immediately
os.environ["GOOGLE_API_KEY"] = "mock_key"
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


from dangcorp.utils import sanitize_log_input
from dangcorp.action_controller import ActionController
from dangcorp.cloud_reporter import CloudReporter
from dangcorp.reasoning_agent import ReasoningAgent

class TestLogSanitization(unittest.TestCase):

    def test_sanitize_log_input(self):
        malicious_string = "Hello\r\nWorld"
        sanitized = sanitize_log_input(malicious_string)
        self.assertEqual(sanitized, "Hello  World")

        benign_string = "Hello World"
        self.assertEqual(sanitize_log_input(benign_string), "Hello World")

        non_string = {"key": "value"}
        self.assertEqual(sanitize_log_input(non_string), {"key": "value"})

    def test_action_controller_sanitization(self):
        node = ActionController()
        node.execute_action("spray\nmalicious", "fire\rmalicious")

        # Verify logger was called with sanitized input
        log_calls = [call[0][0] for call in node.logger.info.call_args_list]
        self.assertTrue(any("spray malicious" in call and "fire malicious" in call for call in log_calls))
        self.assertFalse(any("\n" in call or "\r" in call for call in log_calls))

    @patch('dangcorp.cloud_reporter.urllib.request.urlopen')
    def test_cloud_reporter_sanitization(self, mock_urlopen):
        node = CloudReporter()
        data = {
            "type": "intruder\r",
            "action": "lock\n"
        }
        node.send_alert(data)

        log_calls = [call[0][0] for call in node.logger.warn.call_args_list]
        self.assertTrue(any("intruder " in call and "lock " in call for call in log_calls))
        self.assertFalse(any("\n" in call or "\r" in call for call in log_calls))

    def test_reasoning_agent_sanitization(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        mock_response = MagicMock()
        # Mocking gemini response containing newlines to simulate attack/malformed json parsing
        mock_response.text = '{"threat_detected": true,\n"type": "fire\r",\n"action": "spray\n", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        agent.consult_gemini(MagicMock())

        log_calls = [call[0][0] for call in agent.logger.info.call_args_list]

        # We need to make sure the RAW response log contains sanitized text
        self.assertTrue(any("Gemini Raw Response" in call for call in log_calls))
        for call in log_calls:
            if "Gemini Raw Response" in call:
                self.assertFalse("\n" in call or "\r" in call)


if __name__ == '__main__':
    unittest.main()
