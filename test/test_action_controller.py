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
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()

    def test_command_callback_valid(self):
        msg = MagicMock()
        msg.data = json.dumps({'action': 'spray', 'type': 'fire'})

        self.controller.command_callback(msg)

        # Verify execute_action was called properly
        self.controller.get_logger().info.assert_any_call("EXECUTING ACTION: spray for threat: fire")
        self.controller.cmd_vel_publisher.publish.assert_called_once()
        self.controller.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_command_callback_case_insensitive(self):
        msg = MagicMock()
        msg.data = json.dumps({'action': 'SpRaY', 'type': 'fire'})

        self.controller.command_callback(msg)

        self.controller.get_logger().info.assert_any_call("EXECUTING ACTION: spray for threat: fire")

    def test_command_callback_invalid_type(self):
        msg = MagicMock()
        msg.data = json.dumps({'action': 123, 'type': 'fire'})

        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_once_with("Invalid action type: int")

    def test_command_callback_unauthorized_action(self):
        msg = MagicMock()
        msg.data = json.dumps({'action': 'self_destruct', 'type': 'fire'})

        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_once_with("Unauthorized action requested: self_destruct")

    def test_command_callback_json_decode_error(self):
        msg = MagicMock()
        msg.data = "{invalid_json}"

        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_once_with("Failed to decode command JSON")

if __name__ == '__main__':
    unittest.main()
