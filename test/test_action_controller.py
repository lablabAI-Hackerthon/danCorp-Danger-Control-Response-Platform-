import unittest
from unittest.mock import MagicMock, call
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

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):

    def test_valid_action_dispatch(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire"}'

        controller.command_callback(msg)

        # Verify the zero-velocity publish happened
        controller.cmd_vel_pub.publish.assert_called_once()

        # Verify the logger info about executing action was called
        controller.logger.info.assert_any_call("EXECUTING ACTION: spray for threat: fire")
        controller.logger.info.assert_any_call("--> Activating Hydro Spray (Particle Emitter ON)")

    def test_case_insensitive_action(self):
        controller = ActionController()
        controller.cmd_vel_pub = MagicMock()

        msg = MagicMock()
        msg.data = '{"action": "LOCK", "type": "intruder"}'

        controller.command_callback(msg)
        controller.logger.info.assert_any_call("EXECUTING ACTION: lock for threat: intruder")

    def test_invalid_action_type(self):
        controller = ActionController()

        msg = MagicMock()
        # Invalid type (int) for action
        msg.data = '{"action": 123, "type": "fire"}'

        controller.command_callback(msg)
        controller.logger.error.assert_called_with("Invalid action type: <class 'int'>")

    def test_unauthorized_action(self):
        controller = ActionController()

        msg = MagicMock()
        # Not in ALLOWED_ACTIONS
        msg.data = '{"action": "deploy missiles", "type": "alien"}'

        controller.command_callback(msg)
        controller.logger.warn.assert_called_with("Unauthorized action requested: deploy missiles")

    def test_json_decode_error(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = 'invalid json'

        controller.command_callback(msg)
        controller.logger.error.assert_called_with('Failed to decode command JSON')

    def test_log_sanitization(self):
        controller = ActionController()

        msg = MagicMock()
        msg.data = '{"action": "spray", "type": "fire\\nNEWLINE_INJECTION"}'

        controller.command_callback(msg)
        controller.logger.info.assert_any_call("EXECUTING ACTION: spray for threat: fire NEWLINE_INJECTION")

if __name__ == '__main__':
    unittest.main()
