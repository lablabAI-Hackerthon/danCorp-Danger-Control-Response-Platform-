import unittest
from unittest.mock import MagicMock
import sys
import os
import time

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
# Need to set GOOGLE_API_KEY for ReasoningAgent
os.environ["GOOGLE_API_KEY"] = "mock_key"
from dangcorp.reasoning_agent import ReasoningAgent

class TestBlockingPerformance(unittest.TestCase):
    def test_non_blocking_execution(self):
        # Setting up the agent
        agent = ReasoningAgent()
        agent._trigger_received = True

        # Mocking time
        mock_clock = MagicMock()
        mock_now = MagicMock()
        mock_now.nanoseconds = int(2e9)

        # Proper magic mock for __sub__
        mock_diff = MagicMock()
        mock_diff.nanoseconds = int(2e9)
        mock_now.__sub__.return_value = mock_diff

        mock_clock.now.return_value = mock_now
        agent.get_clock = MagicMock(return_value=mock_clock)

        agent.model = MagicMock()

        # Measure baseline execution time of calling image_callback
        start_time = time.time()

        # Create a mock message
        mock_msg = MagicMock()

        # Simulate long processing in API
        def mock_consult_gemini(*args):
            time.sleep(0.5)
            return {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.consult_gemini = MagicMock(side_effect=mock_consult_gemini)

        # Execute
        agent.image_callback(mock_msg)

        end_time = time.time()
        elapsed = end_time - start_time

        # It should return almost instantly because of ThreadPoolExecutor
        self.assertLess(elapsed, 0.1, "The image_callback is blocking.")

        # Cleanup executor
        agent.destroy_node()

if __name__ == '__main__':
    unittest.main()
