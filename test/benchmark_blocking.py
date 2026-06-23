import unittest
import time
import os
import sys
from unittest.mock import MagicMock

# Set required environment variables before importing
os.environ["GOOGLE_API_KEY"] = "mock_api_key_for_testing"

# Mock classes
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.clock = MagicMock()
        mock_time_diff = MagicMock()
        mock_time_diff.nanoseconds = int(2e9)
        mock_time = MagicMock()
        mock_time.__sub__.return_value = mock_time_diff
        self.clock.now.return_value = mock_time

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def get_clock(self):
        return self.clock

    def destroy_node(self):
        pass

# Setup mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node
sys.modules['rclpy.time'] = MagicMock()
sys.modules['sensor_msgs'] = MagicMock()
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class BenchmarkNodeBlocking(unittest.TestCase):
    def test_image_callback_is_non_blocking(self):
        """
        Verify that image_callback returns almost immediately,
        even if the underlying image processing takes a long time.
        """
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent._trigger_received = True

        # Mock executor to record when task is submitted but not execute it synchronously
        agent.executor = MagicMock()

        start_time = time.time()
        agent.image_callback(MagicMock())
        end_time = time.time()

        duration = end_time - start_time

        self.assertLess(duration, 0.1, "Callback took too long, it might be blocking the thread.")
        agent.executor.submit.assert_called_once()

if __name__ == '__main__':
    unittest.main()
