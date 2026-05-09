import unittest
from unittest.mock import MagicMock, patch
import json
import os
import sys

# Mock ROS 2 modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()
sys.modules['sensor_msgs'] = MagicMock()
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()

class MockNode:
    def __init__(self, name):
        self.name = name
        self.logger = MagicMock()

    def get_logger(self):
        return self.logger

    def create_subscription(self, *args, **kwargs):
        return MagicMock()

    def create_publisher(self, *args, **kwargs):
        return MagicMock()

    def declare_parameter(self, *args, **kwargs):
        return MagicMock()

    def get_parameter(self, *args, **kwargs):
        return MagicMock()

    def get_clock(self):
        return MagicMock()

    def destroy_node(self):
        pass

with patch('rclpy.node.Node', MockNode):
    from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    @patch('os.environ.get')
    def test_missing_api_key(self, mock_env_get):
        mock_env_get.return_value = None

        with self.assertRaises(ValueError):
            ReasoningAgent()

    @patch('os.environ.get')
    def test_initialization(self, mock_env_get):
        mock_env_get.return_value = 'test_key'

        agent = ReasoningAgent()
        self.assertIsNotNone(agent.model)
        agent.destroy_node() # clean up threads

    @patch('os.environ.get')
    def test_image_callback_uninitialized_model(self, mock_env_get):
        mock_env_get.return_value = 'test_key'

        agent = ReasoningAgent()
        agent.model = None
        agent.logger = MagicMock()
        agent.get_logger = MagicMock(return_value=agent.logger)

        agent.image_callback(MagicMock())
        agent.logger.warn.assert_called_with('Gemini model not initialized. Skipping image processing.')
        agent.destroy_node()

if __name__ == '__main__':
    unittest.main()
