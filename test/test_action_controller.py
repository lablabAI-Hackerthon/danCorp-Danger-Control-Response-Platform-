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

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        return MagicMock()

    def get_clock(self):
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

sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()

class TestActionController(unittest.TestCase):
    def setUp(self):
        sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

    def test_command_callback_valid_action(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()
        controller.execute_action = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": "spray", "type": "fire"}'

        controller.command_callback(mock_msg)

        controller.execute_action.assert_called_once_with("spray", "fire")

    def test_command_callback_case_insensitivity(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()
        controller.execute_action = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": "SPray", "type": "fire"}'

        controller.command_callback(mock_msg)

        controller.execute_action.assert_called_once_with("SPray", "fire")

    def test_command_callback_invalid_type(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()
        controller.execute_action = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": 123, "type": "fire"}'

        controller.command_callback(mock_msg)

        controller.logger.warn.assert_called_with('Invalid action type: <class \'int\'>')
        controller.execute_action.assert_not_called()

    def test_command_callback_unauthorized_action(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()
        controller.execute_action = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{"action": "explode", "type": "fire"}'

        controller.command_callback(mock_msg)

        controller.logger.warn.assert_called_with('Unauthorized action requested: explode')
        controller.execute_action.assert_not_called()

    def test_command_callback_json_decode_error(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()
        controller.execute_action = MagicMock()

        mock_msg = MagicMock()
        mock_msg.data = '{invalid_json}'

        controller.command_callback(mock_msg)

        controller.logger.error.assert_called_with('Failed to decode command JSON')
        controller.execute_action.assert_not_called()

    def test_execute_action_halts_robot(self):
        from dangcorp.action_controller import ActionController
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        controller.execute_action("spray", "fire")

        controller.cmd_vel_pub.publish.assert_called_once()

if __name__ == '__main__':
    unittest.main()