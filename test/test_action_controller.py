import unittest
from unittest.mock import MagicMock, patch
import json
import sys

# Mock ROS 2 modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()

# Mock the Node class directly
class MockNode:
    def __init__(self, name):
        self.name = name
        self.logger = MagicMock()

    def get_logger(self):
        return self.logger

    def create_subscription(self, *args, **kwargs):
        return MagicMock()

    def destroy_node(self):
        pass

# Need to apply mock BEFORE importing the module
with patch('rclpy.node.Node', MockNode):
    from dangcorp.action_controller import ActionController

from dangcorp.utils import sanitize_log_input

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.node = ActionController()
        # Ensure logger is a MagicMock for testing
        self.node.logger = MagicMock()
        self.node.get_logger = MagicMock(return_value=self.node.logger)

    def test_command_callback_valid_json(self):
        msg = MagicMock()
        data = {"action": "spray", "type": "Fire"}
        msg.data = json.dumps(data)

        self.node.execute_action = MagicMock()
        self.node.command_callback(msg)

        self.node.execute_action.assert_called_once_with("spray", "Fire")

    def test_command_callback_invalid_json(self):
        msg = MagicMock()
        msg.data = "invalid json"

        self.node.command_callback(msg)
        self.node.logger.error.assert_called_once_with('Failed to decode command JSON')

    def test_execute_action_spray(self):
        self.node.execute_action("Spray", "Fire")
        self.node.logger.info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_execute_action_lock(self):
        self.node.execute_action("LOCK", "Intruder")
        self.node.logger.info.assert_any_call("--> Locking all doors (Joint Velocity = 0, Color = RED)")

    def test_execute_action_cut_power(self):
        self.node.execute_action("cut power", "Sparks")
        self.node.logger.info.assert_any_call("--> Smart Breaker Triggered: Power OFF")

    def test_execute_action_close_valve(self):
        self.node.execute_action("Close Valve", "Gas Leak")
        self.node.logger.info.assert_any_call("--> Gas Valve Actuator: CLOSED")

    def test_execute_action_generic(self):
        self.node.execute_action("Unknown Action", "Unknown Threat")
        sanitized_action = sanitize_log_input("Unknown Action")
        self.node.logger.info.assert_any_call(f"--> Generic Action Triggered: {sanitized_action}")

if __name__ == '__main__':
    unittest.main()
