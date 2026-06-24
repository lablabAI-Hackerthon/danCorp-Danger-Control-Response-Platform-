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
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_execute_valid_action_spray(self):
        node = ActionController()

        # Test command callback
        msg = MagicMock()
        msg.data = json.dumps({"action": "spray", "type": "fire"})

        node.command_callback(msg)

        # Verify logger called with expected message
        # We need to check if info was called with "Activating Hydro Spray"

        # node.get_logger() returns a MagicMock
        # info() is a method on that mock

        # Collect all calls to info
        calls = node.get_logger().info.call_args_list
        # calls is a list of calls. Each call is (args, kwargs).
        # We look for "Hydro Spray" in args[0]

        found = False
        for call in calls:
            if "Hydro Spray" in call[0][0]:
                found = True
                break
        self.assertTrue(found)

    def test_execute_valid_action_lock(self):
        node = ActionController()
        msg = MagicMock()
        msg.data = json.dumps({"action": "lock", "type": "intruder"})
        node.command_callback(msg)

        calls = node.get_logger().info.call_args_list
        found = False
        for call in calls:
            if "Locking all doors" in call[0][0]:
                found = True
                break
        self.assertTrue(found)

    def test_execute_invalid_action(self):
        node = ActionController()
        msg = MagicMock()
        msg.data = json.dumps({"action": "dance", "type": "party"})
        node.command_callback(msg)

        # Should warn
        calls = node.get_logger().warn.call_args_list
        found = False
        for call in calls:
            if "Invalid Action Attempted" in call[0][0]:
                found = True
                break
        self.assertTrue(found)

    def test_json_error(self):
        node = ActionController()
        msg = MagicMock()
        msg.data = "invalid json"
        node.command_callback(msg)

        calls = node.get_logger().error.call_args_list
        found = False
        for call in calls:
            if "Failed to decode" in call[0][0]:
                found = True
                break
        self.assertTrue(found)

if __name__ == '__main__':
    unittest.main()
