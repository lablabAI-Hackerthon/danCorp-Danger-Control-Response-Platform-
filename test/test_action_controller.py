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

# Mock rclpy modules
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
    def test_valid_action_dispatch(self):
        controller = ActionController()
        # Mock publisher
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = json.dumps({"action": "spray", "type": "fire"})

        controller.command_callback(msg)

        controller.get_logger().info.assert_any_call("EXECUTING ACTION: spray for threat: fire")
        controller.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

        # Verify robot was halted
        controller.cmd_vel_pub.publish.assert_called_once()

    def test_case_insensitivity(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = json.dumps({"action": "SpRaY", "type": "fire"})

        controller.command_callback(msg)

        controller.get_logger().info.assert_any_call("EXECUTING ACTION: spray for threat: fire")

    def test_invalid_action_type(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = json.dumps({"action": 123, "type": "fire"})

        controller.command_callback(msg)

        controller.get_logger().error.assert_called_with("Invalid action type: int")

    def test_unauthorized_action(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = json.dumps({"action": "explode", "type": "enemy"})

        controller.command_callback(msg)

        controller.get_logger().error.assert_called_with("Unauthorized action requested: explode")

    def test_json_decode_error(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = "{invalid json"

        controller.command_callback(msg)

        controller.get_logger().error.assert_called_with("Failed to decode command JSON")

if __name__ == '__main__':
    unittest.main()
