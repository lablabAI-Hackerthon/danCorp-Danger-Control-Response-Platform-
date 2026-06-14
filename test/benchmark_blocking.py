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
        p.value = 0.0 # no throttle
        return p
    def get_clock(self):
        c = MagicMock()
        t = MagicMock()
        t.__sub__.return_value = MagicMock(nanoseconds=int(1e9))
        c.now.return_value = t
        return c
    def destroy_node(self): pass

mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

os.environ["GOOGLE_API_KEY"] = "mock_key"
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

def run_benchmark():
    agent = ReasoningAgent()
    agent.model = MagicMock()

    # Mock consult_gemini to simulate latency
    def mock_consult(*args, **kwargs):
        time.sleep(0.5) # 500ms API latency
        return {"threat_detected": False}
    agent.consult_gemini = mock_consult

    agent._trigger_received = True

    start_time = time.time()
    agent.image_callback(MagicMock())
    end_time = time.time()

    # The main thread should not block, so time should be very small
    duration = end_time - start_time
    print(f"Blocking duration: {duration:.4f}s")
    if duration > 0.1:
        print("FAILED: Main thread blocked!")
        sys.exit(1)
    else:
        print("SUCCESS: Main thread did not block.")

if __name__ == "__main__":
    run_benchmark()
