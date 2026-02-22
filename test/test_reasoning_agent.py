import sys
from unittest.mock import MagicMock

# --- MOCKING ROS DEPENDENCIES BEFORE IMPORT ---
mock_rclpy = MagicMock()
sys.modules["rclpy"] = mock_rclpy

# Create a proper MockNode class
class MockNode:
    def __init__(self, node_name):
        self.node_name = node_name
        self.get_logger = MagicMock()
        self.create_publisher = MagicMock()
        self.create_subscription = MagicMock()
        self.declare_parameter = MagicMock()
        self.get_parameter = MagicMock()
        # Default parameter value
        self.get_parameter.return_value.value = None

# Mock the module
mock_rclpy_node = MagicMock()
mock_rclpy_node.Node = MockNode
sys.modules["rclpy.node"] = mock_rclpy_node

mock_std_msgs = MagicMock()
# We need to make sure attributes are settable
mock_std_msgs.msg.String = MagicMock
mock_std_msgs.msg.Bool = MagicMock
sys.modules["std_msgs"] = mock_std_msgs
sys.modules["std_msgs.msg"] = mock_std_msgs.msg

mock_sensor_msgs = MagicMock()
mock_sensor_msgs.msg.Image = MagicMock
sys.modules["sensor_msgs"] = mock_sensor_msgs
sys.modules["sensor_msgs.msg"] = mock_sensor_msgs.msg

sys.modules["cv_bridge"] = MagicMock()
sys.modules["cv2"] = MagicMock()
sys.modules["google"] = MagicMock()
sys.modules["google.generativeai"] = MagicMock()
sys.modules["PIL"] = MagicMock()
# ----------------------------------------------

import unittest
from unittest.mock import patch

# Add current directory to path
sys.path.append('.')

# Now import the class under test
from dangcorp.reasoning_agent import ReasoningAgent

class TestReasoningAgent(unittest.TestCase):
    def test_trigger_logic(self):
        # Instantiate agent
        agent = ReasoningAgent()

        # Verify it's an instance of our class
        self.assertIsInstance(agent, ReasoningAgent)

        # Setup agent state
        agent.model = MagicMock()
        agent.latest_image = MagicMock()
        agent.processing = False

        # Call trigger_callback with True
        msg = MagicMock()
        msg.data = True

        # We need to mock consult_gemini because it calls the API
        with patch.object(agent, 'consult_gemini') as mock_consult:
            # Mock return value
            mock_consult.return_value = {"threat_detected": True, "type": "fire", "action": "spray", "confidence": 0.9}

            # Call the callback
            agent.trigger_callback(msg)

            # Verify consult_gemini called
            mock_consult.assert_called_once()

            # Verify publish called
            agent.publisher_.publish.assert_called_once()

            # Verify content of published message
            args, _ = agent.publisher_.publish.call_args
            published_msg = args[0]

            # We need to check if published_msg.data matches expectation
            import json
            expected_data = json.dumps(mock_consult.return_value)
            self.assertEqual(published_msg.data, expected_data)

if __name__ == '__main__':
    unittest.main()
