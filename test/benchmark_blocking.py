import time
from unittest.mock import MagicMock
import os
import sys

# Ensure environment is set
os.environ["GOOGLE_API_KEY"] = "benchmark_key"

# Simple mocks to allow reasoning_agent to load without ROS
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
sys.modules['PIL.Image'] = MagicMock()

# Adjust path to find dangcorp
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

def run_benchmark():
    agent = ReasoningAgent()
    agent.model = MagicMock()

    # Simulate a slow API call by mocking consult_gemini
    def mock_consult_gemini(image):
        time.sleep(0.5)  # 500ms delay
        return {"threat_detected": False}

    agent.consult_gemini = mock_consult_gemini

    # Setup for successful callback processing
    agent._trigger_received = True
    agent.bridge = MagicMock()

    # Mock clock and parameters
    mock_clock = MagicMock()
    mock_time = MagicMock()
    mock_time.nanoseconds = int(2e9)
    mock_clock.now.return_value = mock_time
    agent.get_clock = MagicMock(return_value=mock_clock)

    mock_param = MagicMock()
    mock_param.value = 0.0 # No throttling delay required
    agent.get_parameter = MagicMock(return_value=mock_param)

    print("Measuring callback blocking time...")
    start_time = time.time()

    # Trigger callback
    agent.image_callback(MagicMock())

    end_time = time.time()
    duration = end_time - start_time
    print(f"Callback returned in: {duration:.4f} seconds")

    # Assert non-blocking (should return almost instantly)
    if duration < 0.1:
        print("Success: Callback is non-blocking!")
    else:
        print("Failure: Callback blocked the thread!")

    agent.destroy_node()

if __name__ == '__main__':
    run_benchmark()
