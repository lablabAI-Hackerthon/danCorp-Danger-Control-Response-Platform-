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

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
# We need rclpy.node.Node to be our MockNode class
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['std_msgs.msg'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.cloud_reporter import CloudReporter

class TestCloudReporter(unittest.TestCase):
    def test_alert_callback_threat_detected(self):
        reporter = CloudReporter()
        reporter.send_alert = MagicMock()

        # Mock incoming command
        mock_msg = MagicMock()
        mock_msg.data = '{"threat_detected": true, "type": "fire", "action": "spray"}'

        # Test method
        reporter.alert_callback(mock_msg)

        # Verify send_alert was called
        reporter.send_alert.assert_called_once()
        args, _ = reporter.send_alert.call_args
        self.assertEqual(args[0]['type'], 'fire')

    def test_alert_callback_no_threat(self):
        reporter = CloudReporter()
        reporter.send_alert = MagicMock()

        # Mock incoming command
        mock_msg = MagicMock()
        mock_msg.data = '{"threat_detected": false, "type": "none", "action": "none"}'

        # Test method
        reporter.alert_callback(mock_msg)

        # Verify send_alert was NOT called
        reporter.send_alert.assert_not_called()

    def test_alert_callback_invalid_json(self):
        reporter = CloudReporter()
        reporter.send_alert = MagicMock()
        reporter.logger.error = MagicMock()

        # Mock incoming command with invalid JSON
        mock_msg = MagicMock()
        mock_msg.data = '{"threat_detected": true, "type": "fire", "action": "spray"'

        # Test method
        reporter.alert_callback(mock_msg)

        # Verify send_alert was NOT called
        reporter.send_alert.assert_not_called()

        # Verify error was logged
        reporter.logger.error.assert_called_with('Failed to decode alert JSON')

    def test_send_alert(self):
        reporter = CloudReporter()
        reporter.logger.warn = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray"}

        # Test method
        reporter.send_alert(data)

        # Verify warn was called multiple times
        self.assertEqual(reporter.logger.warn.call_count, 4)

        # Verify specific log message
        found = False
        for call in reporter.logger.warn.mock_calls:
            if "Message: Threat detected: fire. Action taken: spray." in call.args[0]:
                found = True
        self.assertTrue(found)

if __name__ == '__main__':
    unittest.main()
