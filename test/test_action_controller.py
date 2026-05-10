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

# Make sure both the base module and the .msg submodules are independently mocked
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_command_callback_valid_json(self):
        controller = ActionController()
        controller.execute_action = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire"}'

        controller.command_callback(msg)

        controller.execute_action.assert_called_once_with("spray", "fire")

    def test_command_callback_invalid_json(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = 'invalid json'

        controller.command_callback(msg)

        controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_execute_action_spray(self):
        controller = ActionController()
        controller.execute_action("Spray", "fire")
        controller.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_execute_action_lock(self):
        controller = ActionController()
        controller.execute_action("LOCK doors", "intruder")
        controller.get_logger().info.assert_any_call("--> Locking all doors (Joint Velocity = 0, Color = RED)")

    def test_execute_action_cut_power(self):
        controller = ActionController()
        controller.execute_action("cut power", "electrical fault")
        controller.get_logger().info.assert_any_call("--> Smart Breaker Triggered: Power OFF")

    def test_execute_action_close_valve(self):
        controller = ActionController()
        controller.execute_action("Close Valve", "gas leak")
        controller.get_logger().info.assert_any_call("--> Gas Valve Actuator: CLOSED")

    def test_execute_action_generic(self):
        controller = ActionController()
        controller.execute_action("dance", "boredom")
        controller.get_logger().info.assert_any_call("--> Generic Action Triggered: dance")

if __name__ == '__main__':
    unittest.main()
