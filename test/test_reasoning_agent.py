import unittest
from unittest.mock import MagicMock, patch
import json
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

# Mock modules
sys.modules['rclpy'] = MagicMock()
# We need rclpy.node.Node to be our MockNode class
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules['rclpy.node'] = mock_rclpy_node

sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

# Now import the module under test
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def test_consult_gemini_success(self):
        agent = ReasoningAgent()
        # Overwrite the model created in __init__ with a fresh mock we control
        agent.model = MagicMock()

        # Mock Gemini response
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.95}'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertTrue(result['threat_detected'])
        self.assertEqual(result['type'], 'fire')

    def test_consult_gemini_json_cleanup(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()

        # Mock Gemini response with markdown
        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": false, "type": "none", "action": "none", "confidence": 1.0}\n```'
        agent.model.generate_content.return_value = mock_response

        # Test method
        result = agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertIsInstance(result, dict)
        self.assertFalse(result['threat_detected'])

    def test_process_decision_threat(self):
        agent = ReasoningAgent()
        agent.publisher_ = MagicMock()

        data = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.95}
        agent.process_decision(data)

        # Verify publish called
        agent.publisher_.publish.assert_called_once()

        # Check the payload
        args, _ = agent.publisher_.publish.call_args
        msg = args[0]

        # msg is an instance of std_msgs.msg.String (which is a Mock)
        # We check if data attribute was set.
        # Since String() is a Mock, msg is a Mock.
        # msg.data = ... sets the attribute.
        self.assertIn('spray', msg.data)

    def test_trigger_callback_success(self):
        agent = ReasoningAgent()
        agent.model = MagicMock()
        agent.bridge = MagicMock()

        # Set a dummy image
        agent.latest_image = MagicMock()

        # Mock bridge conversion
        agent.bridge.imgmsg_to_cv2.return_value = MagicMock() # cv_image

        # Mock cv2.cvtColor
        with patch('cv2.cvtColor') as mock_cvtColor:
            mock_cvtColor.return_value = MagicMock() # rgb_image

            # Mock PIL Image
            with patch('PIL.Image.fromarray') as mock_pil:
                mock_pil.return_value = MagicMock()

                # Mock consult_gemini
                with patch.object(agent, 'consult_gemini') as mock_consult:
                    mock_consult.return_value = {"threat_detected": True}

                    with patch.object(agent, 'process_decision') as mock_process:

                        # Trigger message
                        trigger_msg = MagicMock()
                        trigger_msg.data = True

                        agent.trigger_callback(trigger_msg)

                        mock_consult.assert_called_once()
                        mock_process.assert_called_once()

    def test_trigger_callback_no_image(self):
        agent = ReasoningAgent()
        agent.latest_image = None

        with patch.object(agent, 'consult_gemini') as mock_consult:
            trigger_msg = MagicMock()
            trigger_msg.data = True

            agent.trigger_callback(trigger_msg)

            mock_consult.assert_not_called()

    def test_trigger_callback_already_processing(self):
        agent = ReasoningAgent()
        agent.latest_image = MagicMock()
        agent.processing = True

        with patch.object(agent, 'consult_gemini') as mock_consult:
            trigger_msg = MagicMock()
            trigger_msg.data = True

            agent.trigger_callback(trigger_msg)

            mock_consult.assert_not_called()

if __name__ == '__main__':
    unittest.main()
