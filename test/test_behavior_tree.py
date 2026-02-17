import unittest
from unittest.mock import MagicMock
import py_trees
import time
import sys
import os

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()

# Import module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.behavior_tree_node import AnomalyDetected, ConsultGemini, ExecuteContainment

class TestBehaviorTree(unittest.TestCase):
    def test_anomaly_detected(self):
        behavior = AnomalyDetected("Test Anomaly")

        # Initially should fail (time < 10)
        # We can't easily control time.time() without mocking it globally or injecting time source.
        # But we can modify start_time.
        behavior.start_time = time.time()
        self.assertEqual(behavior.update(), py_trees.common.Status.FAILURE)

        # Simulate time passing
        behavior.start_time = time.time() - 11.0
        self.assertEqual(behavior.update(), py_trees.common.Status.SUCCESS)

    def test_consult_gemini(self):
        mock_node = MagicMock()
        behavior = ConsultGemini("Test Consult", mock_node)

        # Test Initialise
        behavior.initialise()
        mock_node.cmd_vel_pub.publish.assert_called_once()
        mock_node.trigger_pub.publish.assert_called_once()

        # In current logic, blackboard is shared globally in tests?
        # py_trees.blackboard.Blackboard() creates a Client to the global blackboard.
        # So we need to ensure isolation or cleanup.
        # But for this simple test, it's fine.

        # Test Update (Running)
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.RUNNING)

        # Test Update (Success)
        behavior.blackboard.result_received = True
        behavior.blackboard.threat_detected = True
        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.SUCCESS)

    def test_execute_containment(self):
        mock_node = MagicMock()
        behavior = ExecuteContainment("Test Containment", mock_node)

        status = behavior.update()
        self.assertEqual(status, py_trees.common.Status.SUCCESS)

if __name__ == '__main__':
    unittest.main()
