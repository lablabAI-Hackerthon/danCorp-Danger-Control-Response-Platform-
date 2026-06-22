import unittest
from unittest.mock import MagicMock
import sys
import os

# Create a dummy Node class to inherit from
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

# Mock modules
sys.modules['rclpy'] = MagicMock()
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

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
os.environ["GOOGLE_API_KEY"] = "mock_key"
from dangcorp.reasoning_agent import ReasoningAgent

class TestThrottlingBaseline(unittest.TestCase):
    def test_image_throttling(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # We need the trigger to be received to process any frame
        agent._trigger_received = True

        mock_msg = MagicMock()

        # Mock the clock
        mock_clock = MagicMock()
        agent.get_clock = MagicMock(return_value=mock_clock)

        # First frame at t=0.5s
        t1 = MagicMock()
        t1.nanoseconds = int(0.5e9)

        mock_diff1 = MagicMock()
        mock_diff1.nanoseconds = int(0.5e9)
        t1.__sub__.return_value = mock_diff1

        mock_clock.now.return_value = t1

        # Should NOT process because interval is 1.0s and last is 0
        agent.image_callback(mock_msg)

        # Manually reset lock and trigger (as if we processed) to test time properly
        # But wait, it didn't process, so trigger is still True

        # Second frame at t=1.1s
        t2 = MagicMock()
        t2.nanoseconds = int(1.1e9)

        mock_diff2 = MagicMock()
        mock_diff2.nanoseconds = int(1.1e9)
        t2.__sub__.return_value = mock_diff2

        mock_clock.now.return_value = t2

        agent.image_callback(mock_msg)

        # Should have processed t2 frame, consuming the trigger
        self.assertFalse(agent._trigger_received, "Trigger should be consumed after processing a frame.")
        self.assertEqual(agent.last_processed_time, t2)

        agent.destroy_node()

if __name__ == '__main__':
    unittest.main()
