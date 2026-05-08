import unittest
import sys
from unittest.mock import MagicMock, patch
import json

# Mock rclpy and std_msgs.msg BEFORE importing ActionController
mock_rclpy = MagicMock()
sys.modules['rclpy'] = mock_rclpy
sys.modules['rclpy.node'] = MagicMock()

mock_std_msgs = MagicMock()
sys.modules['std_msgs'] = mock_std_msgs
sys.modules['std_msgs.msg'] = MagicMock()
mock_string = MagicMock()
sys.modules['std_msgs.msg'].String = mock_string

class MockNode:
    def __init__(self, *args, **kwargs):
        self.logger = MagicMock()

    def get_logger(self):
        return self.logger

    def create_subscription(self, *args, **kwargs):
        return MagicMock()

with patch('rclpy.node.Node', MockNode):
    from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.node = ActionController()
        # Reset logger mock between tests
        self.node.get_logger().reset_mock()

    def test_json_decode_error_logging(self):
        mock_msg = MagicMock()
        mock_msg.data = "invalid json"

        self.node.command_callback(mock_msg)

        self.node.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_spray_action_case_insensitive(self):
        mock_msg = MagicMock()
        command = {"action": "SPraY", "type": "Fire"}
        mock_msg.data = json.dumps(command)

        self.node.command_callback(mock_msg)

        self.node.get_logger().info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_lock_action(self):
        mock_msg = MagicMock()
        command = {"action": "Lock doors", "type": "Intruder"}
        mock_msg.data = json.dumps(command)

        self.node.command_callback(mock_msg)

        self.node.get_logger().info.assert_any_call("--> Locking all doors (Joint Velocity = 0, Color = RED)")

    def test_cut_power_action(self):
        mock_msg = MagicMock()
        command = {"action": "Cut Power", "type": "Electrical Fault"}
        mock_msg.data = json.dumps(command)

        self.node.command_callback(mock_msg)

        self.node.get_logger().info.assert_any_call("--> Smart Breaker Triggered: Power OFF")

    def test_close_valve_action(self):
        mock_msg = MagicMock()
        command = {"action": "CLOSE VALVE", "type": "Gas Leak"}
        mock_msg.data = json.dumps(command)

        self.node.command_callback(mock_msg)

        self.node.get_logger().info.assert_any_call("--> Gas Valve Actuator: CLOSED")

    def test_generic_action(self):
        mock_msg = MagicMock()
        command = {"action": "Run Away", "type": "Unknown"}
        mock_msg.data = json.dumps(command)

        self.node.command_callback(mock_msg)

        self.node.get_logger().info.assert_any_call("--> Generic Action Triggered: Run Away")

    def test_sanitization_in_execution_logging(self):
        mock_msg = MagicMock()
        command = {"action": "Log\nInjection", "type": "Threat\rType"}
        mock_msg.data = json.dumps(command)

        self.node.command_callback(mock_msg)

        self.node.get_logger().info.assert_any_call("EXECUTING ACTION: Log Injection for threat: Threat Type")

if __name__ == '__main__':
    unittest.main()
