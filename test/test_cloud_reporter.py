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

    def declare_parameter(self, name, default_value):
        pass

    def get_parameter(self, name):
        mock_param = MagicMock()
        mock_param.get_parameter_value().string_value = "fake_val"
        return mock_param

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

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.cloud_reporter import CloudReporter

class TestCloudReporter(unittest.TestCase):
    @patch('urllib.request.urlopen')
    @patch('urllib.request.Request')
    def test_send_alert(self, mock_request, mock_urlopen):
        reporter = CloudReporter()

        # Setup mock response
        mock_response = MagicMock()
        mock_response.status = 201
        mock_urlopen.return_value.__enter__.return_value = mock_response

        # Call the method
        data = {"threat_detected": True, "type": "fire", "action": "spray"}
        reporter.send_alert(data)

        # Verify
        self.assertTrue(mock_urlopen.called)
        self.assertTrue(mock_request.called)

    def test_alert_callback_json_error(self):
        reporter = CloudReporter()

        mock_msg = MagicMock()
        mock_msg.data = "invalid json"

        reporter.alert_callback(mock_msg)

        reporter.logger.error.assert_called_with('Failed to decode command JSON')

if __name__ == '__main__':
    unittest.main()
