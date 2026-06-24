import unittest
from unittest.mock import MagicMock, patch
import sys
import os

# Create Mock Modules first
mock_rclpy = MagicMock()
mock_rclpy_node = MagicMock()
mock_py_trees = MagicMock()
mock_py_trees_behaviour = MagicMock()
mock_py_trees_blackboard = MagicMock()
mock_py_trees_common = MagicMock()

# Configure specific attributes needed for inheritance
class MockBehaviour:
    def __init__(self, name):
        self.name = name
    def initialise(self): pass
    def update(self): pass
    def terminate(self, new_status): pass

mock_py_trees_behaviour.Behaviour = MockBehaviour

# Configure specific attributes needed for constants
mock_py_trees_common.Status.SUCCESS = 'SUCCESS'
mock_py_trees_common.Status.FAILURE = 'FAILURE'
mock_py_trees_common.Status.RUNNING = 'RUNNING'
mock_py_trees_common.Access.WRITE = 'WRITE'

# Inject into sys.modules
sys.modules['rclpy'] = mock_rclpy
sys.modules['rclpy.node'] = mock_rclpy_node
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['geometry_msgs.msg'] = MagicMock()
sys.modules['py_trees'] = mock_py_trees
sys.modules['py_trees.behaviour'] = mock_py_trees_behaviour
sys.modules['py_trees.blackboard'] = mock_py_trees_blackboard
sys.modules['py_trees.common'] = mock_py_trees_common
sys.modules['py_trees.composites'] = MagicMock()
sys.modules['py_trees.trees'] = MagicMock()
sys.modules['py_trees.behaviours'] = MagicMock() # Note plural

# Connect attributes on the main py_trees mock to the sub-mocks
mock_py_trees.behaviour = mock_py_trees_behaviour
mock_py_trees.blackboard = mock_py_trees_blackboard
mock_py_trees.common = mock_py_trees_common

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.behavior_tree_node import ConsultGemini, ExecuteContainment

class TestBehaviorTreeLogic(unittest.TestCase):
    def test_consult_gemini(self):
        node = MagicMock()
        blackboard = MagicMock()

        # Instantiate the behaviour
        behaviour = ConsultGemini("Consult", node, blackboard)

        # Test initialise
        behaviour.initialise()
        node.cmd_vel_pub.publish.assert_called_once() # Should stop robot
        node.trigger_pub.publish.assert_called_once() # Should trigger Gemini

        # Verify blackboard cleared (mocked assignment)
        # Since blackboard is a Mock, any assignment sets an attribute.
        # We check if gemini_result was set to None.
        # However, accessing .gemini_result on a fresh mock returns a NEW mock, not None.
        # But here we assigned it.
        # Wait, if we assign None, then accessing it returns None.
        self.assertIsNone(blackboard.gemini_result)

        # Test update - waiting
        # We need to simulate blackboard state.
        # Since behaviour.blackboard IS the blackboard mock we passed:
        blackboard.gemini_result = None
        status = behaviour.update()
        self.assertEqual(status, 'RUNNING')

        # Test update - result received
        blackboard.gemini_result = {'some': 'data'}
        status = behaviour.update()
        self.assertEqual(status, 'SUCCESS')

    def test_execute_containment_threat(self):
        node = MagicMock()
        blackboard = MagicMock()

        behaviour = ExecuteContainment("Execute", node, blackboard)

        # Scenario: Threat Detected
        blackboard.gemini_result = {'threat_detected': True, 'type': 'fire', 'action': 'spray', 'confidence': 0.9}
        status = behaviour.update()

        self.assertEqual(status, 'SUCCESS')
        # Check logs
        node.get_logger().warn.assert_called()
        # Check anomaly reset
        self.assertEqual(blackboard.anomaly_detected, False)

    def test_execute_containment_false_positive(self):
        node = MagicMock()
        blackboard = MagicMock()

        behaviour = ExecuteContainment("Execute", node, blackboard)

        # Scenario: False Positive
        blackboard.gemini_result = {'threat_detected': False}
        status = behaviour.update()

        self.assertEqual(status, 'FAILURE')
        node.get_logger().info.assert_called()
        self.assertEqual(blackboard.anomaly_detected, False)

if __name__ == '__main__':
    unittest.main()
