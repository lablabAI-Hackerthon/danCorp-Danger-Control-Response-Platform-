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

class TestActionControllerSecurity(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()
        self.controller.cmd_vel_pub = MagicMock()
        self.controller.execute_action = MagicMock()

    def test_non_dictionary_payload(self):
        msg = MagicMock()
        msg.data = json.dumps(["spray", "fire"])
        self.controller.command_callback(msg)
        self.controller.logger.error.assert_called_with('Command payload is not a dictionary')
        self.controller.execute_action.assert_not_called()

    def test_invalid_action_type(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": 123, "type": "fire"})
        self.controller.command_callback(msg)
        self.controller.logger.error.assert_called_with('Invalid command format: action and type must be strings')
        self.controller.execute_action.assert_not_called()

    def test_invalid_threat_type(self):
        msg = MagicMock()
        msg.data = json.dumps({"action": "spray", "type": None})
        self.controller.command_callback(msg)
        self.controller.logger.error.assert_called_with('Invalid command format: action and type must be strings')
        self.controller.execute_action.assert_not_called()

if __name__ == '__main__':
    unittest.main()
