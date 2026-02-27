import unittest
from unittest.mock import MagicMock
import sys
import os
import json

# --------------------------------------------------------------------------------
# 1. DEFINE MOCKS
# --------------------------------------------------------------------------------

class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def create_timer(self, interval, callback):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# --------------------------------------------------------------------------------
# 2. INJECT MOCKS
# --------------------------------------------------------------------------------

mock_rclpy = MagicMock()
mock_rclpy.node.Node = MockNode
sys.modules['rclpy'] = mock_rclpy
sys.modules['rclpy.node'] = mock_rclpy.node

sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['geometry_msgs'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()

# --------------------------------------------------------------------------------
# 3. IMPORT TARGET MODULE
# --------------------------------------------------------------------------------
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.action_controller import ActionController

# --------------------------------------------------------------------------------
# 4. TEST CASE
# --------------------------------------------------------------------------------

class TestActionController(unittest.TestCase):

    def setUp(self):
        self.controller = ActionController()
        self.controller.cmd_vel_pub = MagicMock()

    def test_execute_spray(self):
        # Prepare valid JSON command
        msg = MagicMock()
        msg.data = json.dumps({
            "threat_detected": True,
            "type": "fire",
            "action": "activate hydro spray",
            "confidence": 0.95
        })

        self.controller.command_callback(msg)

        # Check that cmd_vel published a stop message
        self.controller.cmd_vel_pub.publish.assert_called_once()

        # Check logs for "Hydro Spray" (checking side effect on logger)
        # Note: In a real test we might inspect the logger calls more strictly
        self.controller.get_logger().info.assert_any_call("--> ACTUATOR: Hydro Spray Activated (Particle Emitter ON)")

    def test_execute_lock(self):
        msg = MagicMock()
        msg.data = json.dumps({
            "threat_detected": True,
            "type": "intruder",
            "action": "lock doors",
            "confidence": 0.99
        })

        self.controller.command_callback(msg)
        self.controller.get_logger().info.assert_any_call("--> ACTUATOR: Smart Locks Engaged (Doors: LOCKED, Color: RED)")

    def test_no_threat(self):
        msg = MagicMock()
        msg.data = json.dumps({
            "threat_detected": False,
            "type": "none",
            "action": "none"
        })

        self.controller.command_callback(msg)
        self.controller.cmd_vel_pub.publish.assert_not_called()
        self.controller.get_logger().info.assert_any_call("Analysis Complete: No threat detected. Continuing patrol.")

if __name__ == '__main__':
    unittest.main()
