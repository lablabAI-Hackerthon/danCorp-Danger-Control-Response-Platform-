import sys
import unittest
from unittest.mock import MagicMock, patch

# Mock ROS and other dependencies
sys.modules['rclpy'] = MagicMock()
sys.modules['rclpy.node'] = MagicMock()
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

# We need a proper MockNode to avoid super().__init__ issues if rclpy.node.Node is mocked blindly
class MockNode:
    def __init__(self, name):
        self.name = name
        self.logger = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def declare_parameter(self, name, default):
        pass

    def get_parameter(self, name):
        param = MagicMock()
        param.value = "test_key"
        return param

sys.modules['rclpy.node'].Node = MockNode

# Import
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def setUp(self):
        self.agent = ReasoningAgent()
        self.agent.model = MagicMock()

    def test_trigger_callback_no_image(self):
        msg = MagicMock()
        msg.data = True
        self.agent.latest_image = None

        self.agent.trigger_callback(msg)
        # Should warn and return
        self.agent.get_logger().warn.assert_called_with('Trigger received but no image available.')

    def test_process_image_success(self):
        # Setup
        self.agent.latest_image = MagicMock()
        self.agent.bridge.imgmsg_to_cv2.return_value = MagicMock() # cv2 image

        # Mock Gemini Response
        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.9}\n```'
        self.agent.model.generate_content.return_value = mock_response

        # Act
        self.agent.process_image()

        # Assert
        self.agent.command_pub.publish.assert_called()
        # Verify JSON content
        call_args = self.agent.command_pub.publish.call_args[0][0]
        import json
        data = json.loads(call_args.data)
        self.assertTrue(data['threat_detected'])
        self.assertEqual(data['type'], 'fire')

if __name__ == '__main__':
    unittest.main()
