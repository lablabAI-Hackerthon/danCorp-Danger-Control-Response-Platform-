import unittest
import sys
import os
import json
from unittest.mock import MagicMock

# Setup the paths
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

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

from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def test_execute_action_spray(self):
        node = ActionController()
        node.execute_action("Spray", "fire")
        node.logger.info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_execute_action_lock(self):
        node = ActionController()
        node.execute_action("LOCK", "intruder")
        node.logger.info.assert_any_call("--> Locking all doors (Joint Velocity = 0, Color = RED)")

    def test_execute_action_cut_power(self):
        node = ActionController()
        node.execute_action("Cut Power", "sparks")
        node.logger.info.assert_any_call("--> Smart Breaker Triggered: Power OFF")

    def test_execute_action_close_valve(self):
        node = ActionController()
        node.execute_action("CLOSE VALVE", "gas")
        node.logger.info.assert_any_call("--> Gas Valve Actuator: CLOSED")

    def test_execute_action_generic(self):
        node = ActionController()
        node.execute_action("do something", "unknown")
        node.logger.info.assert_any_call("--> Generic Action Triggered: do something")

    def test_command_callback_valid_json(self):
        node = ActionController()
        mock_msg = MagicMock()
        mock_msg.data = json.dumps({"action": "spray", "type": "fire"})
        node.command_callback(mock_msg)
        node.logger.info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_command_callback_invalid_json(self):
        node = ActionController()
        mock_msg = MagicMock()
        mock_msg.data = "{invalid_json}"
        node.command_callback(mock_msg)
        node.logger.error.assert_called_with("Failed to decode command JSON")

if __name__ == '__main__':
    unittest.main()
