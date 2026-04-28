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

    def get_clock(self):
        return MagicMock()

    def declare_parameter(self, name, value):
        return MagicMock()

    def get_parameter(self, name):
        return MagicMock()

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['std_msgs.msg'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()

    def test_command_callback_valid_json_spray(self):
        msg = MagicMock()
        msg.data = '{"action": "Hydro Spray", "type": "Fire"}'
        self.controller.command_callback(msg)

        self.controller.get_logger().info.assert_any_call("EXECUTING ACTION: Hydro Spray for threat: Fire")
        self.controller.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_command_callback_valid_json_lock(self):
        msg = MagicMock()
        msg.data = '{"action": "Lock Doors", "type": "Intruder"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().info.assert_any_call("--> Locking all doors (Joint Velocity = 0, Color = RED)")

    def test_command_callback_valid_json_cut_power(self):
        msg = MagicMock()
        msg.data = '{"action": "Cut Power", "type": "Electrical Fault"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().info.assert_any_call("--> Smart Breaker Triggered: Power OFF")

    def test_command_callback_valid_json_close_valve(self):
        msg = MagicMock()
        msg.data = '{"action": "Close Valve", "type": "Gas Leak"}'
        self.controller.command_callback(msg)
        self.controller.get_logger().info.assert_any_call("--> Gas Valve Actuator: CLOSED")

    def test_command_callback_invalid_json(self):
        msg = MagicMock()
        msg.data = 'invalid json'
        self.controller.command_callback(msg)
        self.controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_sanitize_log_input(self):
        msg = MagicMock()
        # json literal \n becomes a real newline after json.loads
        msg.data = '{"action": "Spra\\ny", "type": "Fi\\re"}'
        self.controller.command_callback(msg)
        # Verify newlines and carriage returns are removed
        # 'Fi\re' with backslash r evaluates to a carriage return character which gets replaced by space
        # so 'Fi re'
        # 'Spra\ny' has newline which gets replaced by space so 'Spra y'
        self.controller.get_logger().info.assert_any_call("EXECUTING ACTION: Spra y for threat: Fi e")

if __name__ == '__main__':
    unittest.main()
