import unittest
from unittest.mock import MagicMock, patch
import json
import sys
import os
import py_trees
import time

# Mock ROS modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()

# Define a MockNode that behaves like rclpy.node.Node
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.trigger_pub = MagicMock()
        self.command_sub = MagicMock()
        self.sensor_sub = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def create_timer(self, period, callback):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['std_msgs.msg'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.behavior_tree_node import BehaviorTreeNode

class TestBehaviorTree(unittest.TestCase):
    def setUp(self):
        # Clear blackboard before each test
        py_trees.blackboard.Blackboard.clear()

    def test_initial_state(self):
        node = BehaviorTreeNode()
        # Initial tick should result in RUNNING (Patrol) or SUCCESS (Idle)
        # Sequence: Emergency (Fail) -> Patrol (Running)

        node.behaviour_tree.tick()

        # Check that Patrol is running
        self.assertFalse(node.blackboard.sensor_trigger)

    def test_emergency_sequence_trigger(self):
        node = BehaviorTreeNode()

        # Simulate sensor trigger
        msg = MagicMock()
        msg.data = True
        node.sensor_callback(msg)

        self.assertTrue(node.blackboard.sensor_trigger)

        # First tick: CheckAnomaly (Success) -> ConsultGemini (Running)
        node.behaviour_tree.tick()

        # Check that trigger was published
        node.trigger_pub.publish.assert_called()

    def test_consult_gemini_success_threat(self):
        node = BehaviorTreeNode()

        # 1. Trigger sensor
        node.blackboard.sensor_trigger = True

        # 2. Tick -> ConsultGemini starts (Running)
        node.behaviour_tree.tick()

        # 3. Simulate Gemini response (Threat)
        cmd_msg = MagicMock()
        # We need to properly serialize JSON
        cmd_msg.data = json.dumps({"threat_detected": True, "type": "fire", "action": "spray"})
        node.command_callback(cmd_msg)

        self.assertTrue(node.blackboard.result_received)
        self.assertTrue(node.blackboard.threat_confirmed)

        # 4. Tick -> ConsultGemini (Success) -> ExecuteContainment (Success)
        node.behaviour_tree.tick()

        # Check that sensor_trigger is reset
        self.assertFalse(node.blackboard.sensor_trigger)

    def test_consult_gemini_success_no_threat(self):
        node = BehaviorTreeNode()

        # 1. Trigger sensor
        node.blackboard.sensor_trigger = True

        # 2. Tick -> ConsultGemini starts (Running)
        node.behaviour_tree.tick()

        # 3. Simulate Gemini response (No Threat)
        cmd_msg = MagicMock()
        cmd_msg.data = json.dumps({"threat_detected": False})
        node.command_callback(cmd_msg)

        self.assertTrue(node.blackboard.result_received)
        self.assertFalse(node.blackboard.threat_confirmed)

        # 4. Tick -> ConsultGemini (Success) -> ExecuteContainment (Success - Cleared)
        node.behaviour_tree.tick()

        # Check that sensor_trigger is reset
        self.assertFalse(node.blackboard.sensor_trigger)

if __name__ == '__main__':
    unittest.main()
