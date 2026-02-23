import unittest
from unittest.mock import MagicMock, patch
import sys
import json
import os

# Create a Mock Node class to avoid inheritance issues with MagicMock
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.log_mock = MagicMock()
        self.publishers = []
        self.subscriptions = []

    def create_subscription(self, msg_type, topic, callback, qos):
        sub = MagicMock()
        self.subscriptions.append(sub)
        return sub

    def create_publisher(self, msg_type, topic, qos):
        pub = MagicMock()
        self.publishers.append(pub)
        return pub

    def get_logger(self):
        return self.log_mock

    def destroy_node(self):
        pass

# Mock modules
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()
sys.modules['rclpy.node'].Node = MockNode # Inject our MockNode class
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

# Import the module under test
# We need to make sure dangcorp is in path if running from root
sys.path.append('.')
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        # We need to prevent API key check from warning/failing if we want clean logs,
        # but mostly we want to ensure self.model is set.
        # We can just manually set self.model after init.

        self.node = ReasoningAgent()

        # Inject the mock model manually to simulate it being configured
        self.node.model = MagicMock()

        # Also need to mock bridge properly if it wasn't
        self.node.bridge = MagicMock()

    def test_trigger_without_image(self):
        self.node.latest_image = None
        trigger_msg = MagicMock()
        trigger_msg.data = True

        self.node.trigger_callback(trigger_msg)

        # Should log warning
        self.node.get_logger().warn.assert_called_with('No image received yet. Skipping trigger.')

    def test_trigger_processing(self):
        # Setup
        self.node.latest_image = MagicMock()
        trigger_msg = MagicMock()
        trigger_msg.data = True

        # Mock Bridge result
        self.node.bridge.imgmsg_to_cv2.return_value = MagicMock() # cv_image

        # Mock Gemini Response
        response_mock = MagicMock()
        response_mock.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.9}'
        self.node.model.generate_content.return_value = response_mock

        # Call
        self.node.trigger_callback(trigger_msg)

        # Assertions
        # Check if generate_content was called
        self.node.model.generate_content.assert_called()

        # Check if publish was called
        # self.node.publisher_ is created in __init__ using create_publisher
        # Since we use MockNode, create_publisher returns a MagicMock and appends to self.publishers
        # But ReasoningAgent stores it in self.publisher_

        self.assertTrue(self.node.publisher_.publish.called)

        # Verify published content
        published_msg = self.node.publisher_.publish.call_args[0][0]
        data = json.loads(published_msg.data)
        self.assertTrue(data['threat_detected'])
        self.assertEqual(data['type'], 'fire')

if __name__ == '__main__':
    unittest.main()
