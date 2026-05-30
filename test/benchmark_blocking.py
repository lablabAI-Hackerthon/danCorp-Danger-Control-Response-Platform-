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

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        param_mock = MagicMock()
        param_mock.value = 1.0
        return param_mock

    def get_clock(self):
        clock_mock = MagicMock()
        time_mock = MagicMock()
        time_mock.nanoseconds = 0
        clock_mock.now.return_value = time_mock
        return clock_mock

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.time'] = MagicMock()
# We need rclpy.node.Node to be our MockNode class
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

os.environ["GOOGLE_API_KEY"] = "mock_key"

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestBlocking(unittest.TestCase):
    def test_callback_logic_blocking(self):
        # Simulate delays in callback logic
        agent = ReasoningAgent()

        # Override get_clock to simulate time passing for the throttle
        clock_mock = MagicMock()
        time_mock = MagicMock()
        time_mock.nanoseconds = int(2e9) # 2 seconds
        clock_mock.now.return_value = time_mock
        agent.get_clock = MagicMock(return_value=clock_mock)
        agent._trigger_received = True
        agent.last_processed_time = MagicMock()
        agent.last_processed_time.nanoseconds = 0

        def mock_process_image_task(image):
            time.sleep(0.5) # Simulate blocking call

        agent._process_image_task = mock_process_image_task

        start_time = time.time()
        agent.image_callback(MagicMock())
        end_time = time.time()

        # Ensure it doesn't block main thread
        self.assertLess(end_time - start_time, 0.1)

if __name__ == '__main__':
    unittest.main()
