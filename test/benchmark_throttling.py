import time
import os
import sys
from unittest.mock import MagicMock, patch

sys.modules['rclpy'] = MagicMock()
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

class MockNode:
    def __init__(self, *args, **kwargs):
        self.logger = MagicMock()
    def create_subscription(self, *args, **kwargs): return MagicMock()
    def create_publisher(self, *args, **kwargs): return MagicMock()
    def get_logger(self): return self.logger
    def declare_parameter(self, *args, **kwargs): return MagicMock()
    def get_parameter(self, *args, **kwargs):
        p = MagicMock()
        p.value = 1.0 # 1 sec throttle
        return p
    def get_clock(self): return self.clock_mock
    def destroy_node(self): pass

mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

os.environ["GOOGLE_API_KEY"] = "mock_key"
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

def run_benchmark():
    agent = ReasoningAgent()
    agent.clock_mock = MagicMock()
    agent.model = MagicMock()

    # 1st call
    agent._trigger_received = True
    mock_time_1 = MagicMock()
    mock_time_1.__sub__.return_value = MagicMock(nanoseconds=int(2e9))
    agent.clock_mock.now.return_value = mock_time_1

    agent.executor = MagicMock()
    agent.image_callback(MagicMock())
    call_count_1 = agent.executor.submit.call_count

    agent._is_processing = False
    # 2nd call
    agent._trigger_received = True
    mock_time_2 = MagicMock()
    mock_time_2.__sub__.return_value = MagicMock(nanoseconds=int(0.5e9))
    agent.clock_mock.now.return_value = mock_time_2

    agent.image_callback(MagicMock())
    call_count_2 = agent.executor.submit.call_count

    if call_count_1 == 1 and call_count_2 == 1:
        print("SUCCESS: Throttling working as expected.")
    else:
        print(f"FAILED: Expected call_count_1=1, got {call_count_1}. Expected call_count_2=1, got {call_count_2}")
        sys.exit(1)

if __name__ == "__main__":
    run_benchmark()
