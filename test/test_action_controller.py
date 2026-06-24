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

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_execute_action_valid(self):
        controller = ActionController()
        controller.cmd_vel_publisher = MagicMock()

        controller.execute_action('spray', 'fire')

        # Verify valid action logs its execution and halts robot
        controller.get_logger().info.assert_any_call("EXECUTING ACTION: spray for threat: fire")
        controller.cmd_vel_publisher.publish.assert_called_once()

    def test_execute_action_invalid(self):
        controller = ActionController()
        controller.cmd_vel_publisher = MagicMock()

        controller.execute_action('dance', 'boredom')

        # Verify invalid action is rejected
        controller.get_logger().warn.assert_called_with("Action 'dance' is not in the allowlist. Ignoring.")
        controller.cmd_vel_publisher.publish.assert_not_called()

if __name__ == '__main__':
    unittest.main()
