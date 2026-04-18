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

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_valid_action(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": "spray", "type": "fire"}'

        controller.command_callback(mock_msg)

        # Verify execution logic was hit (Halt published)
        controller.cmd_vel_pub.publish.assert_called_once()

    def test_invalid_action_type(self):
        controller = ActionController()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": 123, "type": "fire"}'

        controller.command_callback(mock_msg)

        # Check that error was logged
        controller.logger.error.assert_called_with("Invalid action type: <class 'int'>")

    def test_unauthorized_action(self):
        controller = ActionController()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": "hack_mainframe", "type": "cyber"}'

        controller.command_callback(mock_msg)

        # Check that error was logged
        controller.logger.error.assert_called_with("Unauthorized action requested: hack_mainframe")

    def test_case_insensitivity(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": "SpRaY", "type": "fire"}'

        controller.command_callback(mock_msg)

        # Verify execution logic was hit
        controller.cmd_vel_pub.publish.assert_called_once()

    def test_json_decode_error(self):
        controller = ActionController()

        mock_msg = MagicMock()
        mock_msg.data = '{invalid json'

        controller.command_callback(mock_msg)

        controller.logger.error.assert_called_with('Failed to decode command JSON')

if __name__ == '__main__':
    unittest.main()
