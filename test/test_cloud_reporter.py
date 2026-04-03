import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.params = {
            'twilio_account_sid': 'test_sid',
            'twilio_auth_token': 'test_token',
            'twilio_from_number': '+123',
            'twilio_to_number': '+456',
        }

    def declare_parameter(self, name, value=None, **kwargs):
        return MagicMock()

    def get_parameter(self, name):
        param = MagicMock()
        param.get_parameter_value().string_value = self.params.get(name, '')
        return param

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node
sys.modules['std_msgs.msg'] = MagicMock()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.cloud_reporter import CloudReporter

class TestCloudReporter(unittest.TestCase):
    @patch('urllib.request.urlopen')
    def test_send_alert_success(self, mock_urlopen):
        reporter = CloudReporter()

        mock_response = MagicMock()
        mock_response.read.return_value = b'{"status": "queued"}'
        mock_urlopen.return_value.__enter__.return_value = mock_response

        data = {'threat_detected': True, 'type': 'fire', 'action': 'spray'}
        reporter.send_alert(data)

        self.assertTrue(reporter.get_logger().warn.called)
        self.assertTrue(mock_urlopen.called)

    def test_alert_callback_json_error(self):
        reporter = CloudReporter()

        msg = MagicMock()
        msg.data = "invalid json"

        reporter.alert_callback(msg)
        reporter.get_logger().error.assert_called_with('Failed to decode command JSON')

if __name__ == '__main__':
    unittest.main()
