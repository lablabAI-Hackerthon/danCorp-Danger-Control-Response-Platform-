import unittest
from unittest.mock import MagicMock
import json
import sys
import os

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
        self.controller.cmd_vel_pub = MagicMock()
        self.controller.execute_action = MagicMock()

    def test_initialization(self):
        self.assertEqual(self.controller.node_name, 'action_controller')
        self.controller.logger.info.assert_called_with('Action Controller Started. Waiting for commands...')

    def test_json_decode_error(self):
        msg = MagicMock()
        msg.data = 'invalid json'
        self.controller.command_callback(msg)
        self.controller.logger.error.assert_called_with('Failed to decode command JSON')
        self.controller.execute_action.assert_not_called()

    def test_valid_command_execution(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "spray", "type": "fire"})
        self.controller.command_callback(msg)
        self.controller.cmd_vel_pub.publish.assert_called_once()
        self.controller.execute_action.assert_called_with("spray", "fire")

    def test_unrecognized_action(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "dance", "type": "boredom"})
        self.controller.command_callback(msg)
        self.controller.logger.warn.assert_called_with('Unrecognized action: dance')
        self.controller.execute_action.assert_not_called()

if __name__ == '__main__':
    unittest.main()
