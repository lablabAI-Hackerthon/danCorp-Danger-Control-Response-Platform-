import unittest
from unittest.mock import MagicMock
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

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node
sys.modules['geometry_msgs'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()
        # Ensure we capture publisher calls
        self.controller.cmd_vel_pub = MagicMock()

    def test_valid_command_dispatch(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "spray", "type": "fire"})
        self.controller.command_callback(msg)

        self.controller.cmd_vel_pub.publish.assert_called_once()

    def test_invalid_json_handling(self):
        msg = MagicMock()
        msg.data = "{invalid json"
        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_case_insensitivity(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "sPrAy", "type": "fire"})
        self.controller.command_callback(msg)

        self.controller.cmd_vel_pub.publish.assert_called_once()

    def test_invalid_type_validation(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": [], "type": "fire"})
        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_with("Invalid action type: <class 'list'>")
        self.controller.cmd_vel_pub.publish.assert_not_called()

    def test_unauthorized_action(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "hack", "type": "fire"})
        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_with("Unauthorized action requested: hack")
        self.controller.cmd_vel_pub.publish.assert_not_called()

if __name__ == '__main__':
    unittest.main()
