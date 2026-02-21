import unittest
from unittest.mock import MagicMock, patch
import sys
import json

# Mock rclpy before importing behavior_tree_node
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()

# Mock ROS messages
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'].Bool = MagicMock
sys.modules['std_msgs.msg'].String = MagicMock

import py_trees
# Need to ensure dangcorp is in path if running directly, but usually handled by test runner
# For explicit python execution:
import os
sys.path.append(os.getcwd())

from dangcorp.behavior_tree_node import CheckAnomaly, ConsultGemini, ExecuteContainment

class TestBehaviors(unittest.TestCase):
    def setUp(self):
        self.node = MagicMock()
        self.node.get_logger.return_value = MagicMock()
        self.node.trigger_pub = MagicMock()

    def test_check_anomaly_success(self):
        self.node.sensor_triggered = True
        behavior = CheckAnomaly("TestAnomaly", self.node)
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.SUCCESS)

    def test_check_anomaly_failure(self):
        self.node.sensor_triggered = False
        behavior = CheckAnomaly("TestAnomaly", self.node)
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.FAILURE)

    def test_consult_gemini_init(self):
        behavior = ConsultGemini("TestConsult", self.node)
        behavior.initialise()
        self.assertFalse(self.node.result_received)
        self.node.trigger_pub.publish.assert_called()

    def test_consult_gemini_running(self):
        self.node.result_received = False
        behavior = ConsultGemini("TestConsult", self.node)
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.RUNNING)

    def test_consult_gemini_success(self):
        self.node.result_received = True
        self.node.latest_result = json.dumps({"threat_detected": True, "type": "fire"})
        behavior = ConsultGemini("TestConsult", self.node)
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.SUCCESS)

    def test_consult_gemini_failure(self):
        self.node.result_received = True
        self.node.latest_result = json.dumps({"threat_detected": False})
        behavior = ConsultGemini("TestConsult", self.node)
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.FAILURE)

if __name__ == '__main__':
    unittest.main()
