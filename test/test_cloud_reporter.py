import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os

# Mock ROS modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()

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

mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node
sys.modules['std_msgs.msg'] = MagicMock()

# Import module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.cloud_reporter import CloudReporter

class TestCloudReporter(unittest.TestCase):
    def test_alert_triggered(self):
        node = CloudReporter()

        msg = MagicMock()
        msg.data = json.dumps({"threat_detected": True, "type": "fire", "action": "spray"})

        node.alert_callback(msg)

        # Verify alert sent (logged)
        calls = node.get_logger().warn.call_args_list
        found = False
        for call in calls:
            if "SENDING EXTERNAL ALERT" in call[0][0]:
                found = True
                break
        self.assertTrue(found)

    def test_no_alert_if_no_threat(self):
        node = CloudReporter()

        msg = MagicMock()
        msg.data = json.dumps({"threat_detected": False})

        node.alert_callback(msg)

        # Verify NO alert sent
        calls = node.get_logger().warn.call_args_list
        found = False
        for call in calls:
            if "SENDING EXTERNAL ALERT" in call[0][0]:
                found = True
                break
        self.assertFalse(found)

    def test_json_error(self):
        node = CloudReporter()

        msg = MagicMock()
        msg.data = "invalid json"

        node.alert_callback(msg)

        # Verify error logged
        calls = node.get_logger().error.call_args_list
        found = False
        for call in calls:
            if "Failed to decode alert JSON" in call[0][0]:
                found = True
                break
        self.assertTrue(found)

if __name__ == '__main__':
    unittest.main()
