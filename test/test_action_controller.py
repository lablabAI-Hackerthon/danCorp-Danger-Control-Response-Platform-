import unittest
from unittest.mock import MagicMock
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
        controller.execute_action.assert_called_once_with('spray', 'fire')

    def test_command_callback_invalid_json(self):
        controller = ActionController()
        controller.execute_action = MagicMock()
        controller.get_logger().error = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire"' # Invalid JSON

        controller.command_callback(msg)
        controller.execute_action.assert_not_called()
        controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_command_callback_invalid_type(self):
        controller = ActionController()
        controller.execute_action = MagicMock()
        controller.get_logger().error = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": 123, "type": "fire"}' # Invalid type

        controller.command_callback(msg)
        controller.execute_action.assert_not_called()
        self.assertTrue(controller.get_logger().error.call_args[0][0].startswith("Invalid action type:"))

    def test_command_callback_unauthorized_action(self):
        controller = ActionController()
        controller.execute_action = MagicMock()
        controller.get_logger().error = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "hack", "type": "fire"}' # Unauthorized action

        controller.command_callback(msg)
        controller.execute_action.assert_not_called()
        self.assertTrue(controller.get_logger().error.call_args[0][0].startswith("Unauthorized action requested:"))

    def test_command_callback_case_insensitivity(self):
        controller = ActionController()
        controller.execute_action = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "SPRAY", "type": "fire"}'

        controller.command_callback(msg)
        controller.execute_action.assert_called_once_with('spray', 'fire')

if __name__ == '__main__':
    unittest.main()
