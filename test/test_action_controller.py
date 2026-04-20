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

# Import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_valid_action_execution(self):
        controller = ActionController()
        # Mock the Twist publisher
        controller.cmd_vel_pub = MagicMock()

        # We also need a proper string mock to pass as msg
        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire"}'

        controller.command_callback(msg)

        # Verify halt command published
        controller.cmd_vel_pub.publish.assert_called_once()
        # Verify the logger info about the action was output
        self.assertTrue(any("Activating Hydro Spray" in call.args[0] for call in controller.logger.info.call_args_list))

    def test_case_insensitive_action(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "LoCk", "type": "intruder"}'

        controller.command_callback(msg)
        self.assertTrue(any("Locking all doors" in call.args[0] for call in controller.logger.info.call_args_list))

    def test_invalid_action_type(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": 123, "type": "unknown"}'

        controller.command_callback(msg)

        # Should log an error about invalid type
        controller.logger.error.assert_called_with("Invalid action type: <class 'int'>")
        # Should NOT have published a halt command
        controller.cmd_vel_pub.publish.assert_not_called()

    def test_unauthorized_action(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "self destruct", "type": "error"}'

        controller.command_callback(msg)

        # Should log unauthorized action
        controller.logger.error.assert_called_with("Unauthorized action requested: self destruct")
        controller.cmd_vel_pub.publish.assert_not_called()

    def test_json_decode_error(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = '{invalid json}'

        controller.command_callback(msg)
        controller.logger.error.assert_called_with("Failed to decode command JSON")

if __name__ == '__main__':
    unittest.main()
