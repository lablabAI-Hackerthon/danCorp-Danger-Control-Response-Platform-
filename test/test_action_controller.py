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

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()

    def test_command_callback_valid_json(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "spray", "type": "fire"})
        self.controller.command_callback(msg)

        # Verify execute_action logic was called (checks the logger calls)
        calls = self.controller.get_logger().info.call_args_list
        # The first call is in __init__, the second in execute_action, the third is the specific action log
        # Ensure we have the specific action logged
        action_call_found = any("--> Activating Hydro Spray" in call[0][0] for call in calls)
        self.assertTrue(action_call_found)

    def test_command_callback_invalid_json(self):
        msg = MagicMock()
        msg.data = "invalid_json"
        self.controller.command_callback(msg)

        self.controller.get_logger().error.assert_called_with('Failed to decode command JSON')

    def test_execute_action_case_insensitivity(self):
        # Test upper case "LOCK"
        self.controller.execute_action("LOCK", "intruder")
        calls = self.controller.get_logger().info.call_args_list
        action_call_found = any("--> Locking all doors" in call[0][0] for call in calls)
        self.assertTrue(action_call_found)

    def test_execute_action_all_types(self):
        actions = [
            ("spray water", "--> Activating Hydro Spray"),
            ("Lock the doors", "--> Locking all doors"),
            ("Cut POWER immediately", "--> Smart Breaker Triggered: Power OFF"),
            ("close valve now", "--> Gas Valve Actuator: CLOSED"),
            ("unknown action", "--> Generic Action Triggered")
        ]

        for action, expected_log in actions:
            self.controller.get_logger().info.reset_mock()
            self.controller.execute_action(action, "test_threat")
            calls = self.controller.get_logger().info.call_args_list
            action_call_found = any(expected_log in call[0][0] for call in calls)
            self.assertTrue(action_call_found, f"Expected '{expected_log}' for action '{action}'")

if __name__ == '__main__':
    unittest.main()
