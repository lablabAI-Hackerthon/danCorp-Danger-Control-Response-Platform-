import unittest
import os
import sys
from unittest.mock import MagicMock

# Set required environment variables before importing
os.environ["GOOGLE_API_KEY"] = "mock_api_key_for_testing"

class MockClock:
    def __init__(self):
        self.current_time_ns = 0

    def now(self):
        mock_now = MagicMock()
        mock_now.nanoseconds = self.current_time_ns

        # We must return a MagicMock that has nanoseconds populated,
        # because the main code uses current_time - self.last_processed_time
        def sub_func(other):
            other_ns = getattr(other, 'nanoseconds', 0)
            if isinstance(other_ns, MagicMock):
                other_ns = 0

            res = MagicMock()
            res.nanoseconds = self.current_time_ns - other_ns
            return res

        mock_now.__sub__ = MagicMock(side_effect=sub_func)
        return mock_now

    def advance(self, seconds):
        self.current_time_ns += int(seconds * 1e9)

# Mock classes
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()
        self.clock = MockClock()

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

mock_time_class = MagicMock()
def mock_time_init(nanoseconds=0):
    res = MagicMock()
    res.nanoseconds = nanoseconds
    return res
mock_time_class.Time = mock_time_init
sys.modules['rclpy.time'] = mock_time_class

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

class BenchmarkImageThrottling(unittest.TestCase):
    def test_throttling_rejects_rapid_frames(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.executor = MagicMock()

        # Advance clock to bypass initial zero state
        agent.get_clock().advance(5.0)

        # First frame should be accepted
        agent._trigger_received = True
        agent.image_callback(MagicMock())

        self.assertEqual(agent.executor.submit.call_count, 1)
        self.assertFalse(agent._trigger_received)

        # Second frame immediately after should be rejected
        agent._trigger_received = True
        agent.image_callback(MagicMock())

        self.assertEqual(agent.executor.submit.call_count, 1)
        self.assertTrue(agent._trigger_received)  # Trigger is still active

        # Third frame 0.5s later should be rejected (interval is 1.0s)
        agent.get_clock().advance(0.5)
        agent.image_callback(MagicMock())

        self.assertEqual(agent.executor.submit.call_count, 1)

        # In the original callback code, if the lock was acquired, the callback logic sets
        # self.last_processed_time = current_time, which means self.last_processed_time is now
        # a Mock object. In our sub_func we handle it, but wait! We didn't clear `self._is_processing`.
        # When `submit` is called, it happens asynchronously in a thread. Since we mocked the executor,
        # `self._process_image_task` is NEVER CALLED, and `self._is_processing` REMAINS TRUE!
        # So we must manually simulate the thread pool task finishing.
        agent._is_processing = False

        # Fourth frame 0.6s later (total 1.1s elapsed) should be accepted
        agent.get_clock().advance(0.6)
        agent._trigger_received = True
        agent.image_callback(MagicMock())

        self.assertEqual(agent.executor.submit.call_count, 2)
        self.assertFalse(agent._trigger_received)

if __name__ == '__main__':
    unittest.main()
