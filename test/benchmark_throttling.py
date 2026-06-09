import time
from unittest.mock import MagicMock
import os
import sys

# Ensure environment is set
os.environ["GOOGLE_API_KEY"] = "benchmark_key"

# Simple mocks to allow reasoning_agent to load without ROS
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

    def declare_parameter(self, name, value):
        pass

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

# Adjust path to find dangcorp
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

def run_benchmark():
    agent = ReasoningAgent()
    agent.model = MagicMock()

    # Mock clock
    mock_clock = MagicMock()

    # Track when the inner task is actually submitted
    agent.executor_pool = MagicMock()

    # Fix the MagicMock overriding our boolean
    agent._is_processing = False

    agent._trigger_received = True

    mock_param = MagicMock()
    mock_param.value = 1.0 # 1 second min_interval
    agent.get_parameter = MagicMock(return_value=mock_param)

    # Needs to be a mock so image_callback works
    agent.bridge = MagicMock()

    print("Simulating 10 callbacks in rapid succession (0.1s apart)...")

    # Explicitly mock rclpy.time.Time so initialization succeeds with an object
    # that returns an int for nanoseconds
    mock_init_time = MagicMock()
    mock_init_time.nanoseconds = 0
    agent.last_processed_time = mock_init_time

    for i in range(10):
        # Simulate time advancing by 0.1s per callback
        mock_time = MagicMock()
        mock_time.nanoseconds = int((1.5 + i * 0.1) * 1e9)
        mock_clock.now.return_value = mock_time
        agent.get_clock = MagicMock(return_value=mock_clock)

        # In a real scenario, the first task runs and completes. Then _is_processing becomes False.
        # The subsequent calls in this loop arrive while _is_processing is False.
        agent._is_processing = False

        # Make sure trigger is set
        agent._trigger_received = True

        agent.image_callback(MagicMock())

    print(f"Total API calls submitted: {agent.executor_pool.submit.call_count}")

    # We expect only 1 call to go through because min_interval is 1.0s and
    # we only simulated 0.9s of total time
    if agent.executor_pool.submit.call_count == 1:
        print("Success: Throttling correctly limited API calls to 1!")
    else:
        print("Failure: Throttling did not limit correctly!")

    agent.destroy_node()

if __name__ == '__main__':
    run_benchmark()
