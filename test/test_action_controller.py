import sys
import unittest
from unittest.mock import MagicMock

# Mock ROS
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()

class MockNode:
    def __init__(self, name):
        self.name = name
        self.logger = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos):
        return MagicMock()

    def get_logger(self):
        return self.logger

sys.modules['rclpy.node'].Node = MockNode

# Import must happen AFTER mocking
from dangcorp.action_controller import ActionController

class TestActionController(unittest.TestCase):
    def setUp(self):
        self.controller = ActionController()

    def test_command_callback_valid_threat(self):
        msg = MagicMock()
        # Mocking the data attribute of the message
        # In ROS 2 python, msg.data is just a string
        msg.data = '{"threat_detected": true, "type": "fire", "action": "spray"}'

        # We need to mock execute_action to verify it's called
        self.controller.execute_action = MagicMock()

        self.controller.command_callback(msg)

        self.controller.execute_action.assert_called_with("spray", "fire")

    def test_command_callback_no_threat(self):
        msg = MagicMock()
        msg.data = '{"threat_detected": false, "type": "none", "action": "none"}'

        self.controller.execute_action = MagicMock()

        self.controller.command_callback(msg)

        self.controller.execute_action.assert_not_called()

    def test_command_callback_invalid_json(self):
        msg = MagicMock()
        msg.data = '{invalid_json'

        self.controller.command_callback(msg)

        # Check that error was logged
        self.controller.get_logger().error.assert_called_with('Failed to decode command JSON')

if __name__ == '__main__':
    unittest.main()
