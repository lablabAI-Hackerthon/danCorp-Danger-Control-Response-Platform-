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

    def declare_parameter(self, name, value):
        pass

    def get_parameter(self, name):
        param_mock = MagicMock()
        param_mock.value = 1.0 # 1 second min interval
        return param_mock

    def get_clock(self):
        return MagicMock()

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

class TestThrottling(unittest.TestCase):
    def test_image_throttling(self):
        agent = ReasoningAgent()

        # Override get_clock to simulate specific times
        clock_mock = MagicMock()

        # Frame 1: 0.0s (Should process)
        time1 = MagicMock()
        time1.nanoseconds = int(2 * 1e9)

        # Frame 2: 0.5s (Should drop)
        time2 = MagicMock()
        time2.nanoseconds = int(2.5 * 1e9)

        # Frame 3: 1.5s (Should process)
        time3 = MagicMock()
        time3.nanoseconds = int(3.5 * 1e9)

        clock_mock.now.side_effect = [time1, time2, time3]
        agent.get_clock = MagicMock(return_value=clock_mock)

        agent.last_processed_time = MagicMock()
        agent.last_processed_time.nanoseconds = 0
        agent.bridge = MagicMock()

        agent._trigger_received = True
        agent.image_callback(MagicMock()) # Frame 1
        agent._trigger_received = True
        agent.image_callback(MagicMock()) # Frame 2
        agent._trigger_received = True
        agent.image_callback(MagicMock()) # Frame 3

        # Verify bridge was only called twice
        self.assertEqual(agent.bridge.imgmsg_to_cv2.call_count, 2)

if __name__ == '__main__':
    unittest.main()
