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
sys.modules['geometry_msgs.msg'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_command_callback_valid(self):
        controller = ActionController()
        controller.execute_action = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire"}'
        controller.command_callback(msg)

        controller.execute_action.assert_called_with("spray", "fire")

    def test_command_callback_invalid_json(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = 'invalid json'
        controller.command_callback(msg)

        controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_command_callback_invalid_action_type(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = '{"action": 123, "type": "fire"}'
        controller.command_callback(msg)

        controller.get_logger().warn.assert_called_with("Invalid action type: <class 'int'>")

    def test_command_callback_unauthorized_action(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = '{"action": "self_destruct", "type": "threat"}'
        controller.command_callback(msg)

        controller.get_logger().warn.assert_called_with("Unauthorized action requested: self_destruct")

    def test_execute_action_case_insensitivity(self):
        controller = ActionController()
        controller.cmd_vel_publisher = MagicMock()

        controller.execute_action("SPraY", "fire")
        controller.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

if __name__ == '__main__':
    unittest.main()
