import sys
from unittest.mock import MagicMock

# --- MOCKING ROS DEPENDENCIES BEFORE IMPORT ---
mock_rclpy = MagicMock()
sys.modules["rclpy"] = mock_rclpy

class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.get_logger = MagicMock()
        self.create_publisher = MagicMock()
        self.create_subscription = MagicMock()
        self.create_timer = MagicMock()

mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules["rclpy.node"] = mock_rclpy_node

mock_std_msgs = MagicMock()
mock_std_msgs.msg.String = MagicMock
mock_std_msgs.msg.Bool = MagicMock
sys.modules["std_msgs"] = mock_std_msgs
sys.modules["std_msgs.msg"] = mock_std_msgs.msg

# PyTrees mocking
mock_py_trees = MagicMock()

class MockBehaviour:
    def __init__(self, name):
        self.name = name
    def update(self):
        pass
    def initialise(self):
        pass
    def terminate(self, new_status):
        pass

mock_py_trees.behaviour.Behaviour = MockBehaviour
mock_py_trees.common.Status.SUCCESS = "SUCCESS"
mock_py_trees.common.Status.FAILURE = "FAILURE"
mock_py_trees.common.Status.RUNNING = "RUNNING"

class MockBlackboard:
    def __init__(self):
        self.sensor_trigger = False
        self.result_received = False
        self.threat_detected = False
        self.threat_data = {}

    # Allow dynamic attributes
    def __setattr__(self, name, value):
        self.__dict__[name] = value
    def __getattr__(self, name):
        if name in self.__dict__:
            return self.__dict__[name]
        return MagicMock() # Return mock for other things if needed

mock_py_trees.blackboard.Blackboard = MockBlackboard

sys.modules["py_trees"] = mock_py_trees
sys.modules["py_trees.behaviour"] = mock_py_trees.behaviour
sys.modules["py_trees.common"] = mock_py_trees.common
sys.modules["py_trees.blackboard"] = mock_py_trees.blackboard
sys.modules["py_trees.composites"] = MagicMock()
sys.modules["py_trees.trees"] = MagicMock()

# ----------------------------------------------

import unittest
from unittest.mock import patch
import json

# Add current directory to path
sys.path.append('.')

# Import module under test
from dangcorp.behavior_tree_node import CheckAnomaly, ConsultGemini

class TestBehaviorTree(unittest.TestCase):
    def test_check_anomaly(self):
        node_mock = MagicMock()

        check_behavior = CheckAnomaly("CheckAnomaly", node_mock)

        # Verify subscription created
        node_mock.create_subscription.assert_called_once()

        # Simulate trigger
        msg = MagicMock()
        msg.data = True
        check_behavior.sensor_callback(msg)

        # Check blackboard via the behavior instance
        self.assertTrue(check_behavior.blackboard.sensor_trigger)

        status = check_behavior.update()
        self.assertEqual(status, "SUCCESS")

    def test_consult_gemini(self):
        node_mock = MagicMock()
        consult_behavior = ConsultGemini("ConsultGemini", node_mock)

        # Verify subscriptions
        node_mock.create_subscription.assert_called()

        # Initialise
        consult_behavior.initialise()
        # Should publish trigger
        node_mock.create_publisher.return_value.publish.assert_called()

        # Update should return RUNNING initially
        status = consult_behavior.update()
        self.assertEqual(status, "RUNNING")

        # Simulate receiving result
        msg = MagicMock()
        msg.data = '{"threat_detected": true}'
        consult_behavior.command_callback(msg)

        # Verify blackboard updated
        self.assertTrue(consult_behavior.blackboard.result_received)
        self.assertTrue(consult_behavior.blackboard.threat_detected)

        status = consult_behavior.update()
        self.assertEqual(status, "SUCCESS")

if __name__ == '__main__':
    unittest.main()
