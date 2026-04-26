import unittest
from unittest.mock import MagicMock
import json
import sys
import os

# Mock modules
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
sys.modules['geometry_msgs.msg'] = MagicMock()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()

    def test_valid_json_handling(self):
        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().info.assert_any_call('EXECUTING ACTION: spray for threat: fire')

    def test_invalid_type_validation(self):
        msg = MagicMock()
        msg.data = '{"action": 123, "type": "fire"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().error.assert_called_with("Invalid action type: <class 'int'>")

    def test_unauthorized_action(self):
        msg = MagicMock()
        msg.data = '{"action": "explode", "type": "enemy"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().error.assert_called_with('Unauthorized action requested: explode')

    def test_case_insensitivity(self):
        msg = MagicMock()
        msg.data = '{"action": "LOCK", "type": "intruder"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().info.assert_any_call('EXECUTING ACTION: lock for threat: intruder')

    def test_json_decode_error(self):
        msg = MagicMock()
        msg.data = '{"action": "spray"'
        self.controller.command_callback(msg)
        self.controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_action_dispatch(self):
        self.controller.execute_action('spray', 'fire')
        self.controller.cmd_vel_pub.publish.assert_called_once()
        self.controller.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

if __name__ == '__main__':
    unittest.main()
