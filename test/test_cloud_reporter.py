import unittest
from unittest.mock import MagicMock
import json
import sys
import os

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

sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node
sys.modules['std_msgs.msg'] = MagicMock()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.cloud_reporter import CloudReporter

class TestCloudReporter(unittest.TestCase):
    def setUp(self):
        self.reporter = CloudReporter()
        self.reporter.send_alert = MagicMock()

    def test_initialization(self):
        self.assertEqual(self.reporter.node_name, 'cloud_reporter')
        self.reporter.logger.info.assert_called_with('Cloud Reporter Started. Ready to send alerts...')

    def test_alert_callback_threat_detected(self):
        msg = MagicMock()
        data = {"threat_detected": True, "type": "fire", "action": "spray"}
        msg.data = json.dumps(data)
        self.reporter.alert_callback(msg)
        self.reporter.send_alert.assert_called_once_with(data)

    def test_alert_callback_no_threat(self):
        msg = MagicMock()
        data = {"threat_detected": False, "type": "fire", "action": "spray"}
        msg.data = json.dumps(data)
        self.reporter.alert_callback(msg)
        self.reporter.send_alert.assert_not_called()

    def test_alert_callback_json_error(self):
        msg = MagicMock()
        msg.data = "invalid json"
        self.reporter.alert_callback(msg)
        self.reporter.logger.error.assert_called_with('Failed to decode command JSON')
        self.reporter.send_alert.assert_not_called()

    def test_send_alert(self):
        # Create a fresh reporter to test the actual send_alert method
        reporter = CloudReporter()
        data = {"threat_detected": True, "type": "intruder", "action": "lock"}
        reporter.send_alert(data)

        self.assertEqual(reporter.logger.warn.call_count, 4)
        reporter.logger.warn.assert_any_call("!!! SENDING EXTERNAL ALERT !!!")
        reporter.logger.warn.assert_any_call("To: Authorities/Owner")
        reporter.logger.warn.assert_any_call("Message: Threat detected: intruder. Action taken: lock.")
        reporter.logger.warn.assert_any_call("!!! ALERT SENT !!!")

if __name__ == '__main__':
    unittest.main()
