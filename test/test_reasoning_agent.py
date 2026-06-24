import unittest
from unittest.mock import MagicMock
import sys
import os

# --------------------------------------------------------------------------------
# 1. DEFINE MOCKS
# --------------------------------------------------------------------------------

class MockNode:
    """Mock for rclpy.node.Node to avoid real ROS node instantiation."""
    def __init__(self, node_name):
        self.node_name = node_name
        self.logger = MagicMock()

    def create_subscription(self, msg_type, topic, callback, qos_profile):
        return MagicMock()

    def create_publisher(self, msg_type, topic, qos_profile):
        return MagicMock()

    def create_timer(self, interval, callback):
        return MagicMock()

    def get_logger(self):
        return self.logger

    def destroy_node(self):
        pass

# --------------------------------------------------------------------------------
# 2. INJECT MOCKS INTO SYS.MODULES
# --------------------------------------------------------------------------------
# We must mock modules *before* importing the target code.

# Mock rclpy
mock_rclpy = MagicMock()
mock_rclpy.node.Node = MockNode  # Important: make Node point to our class
sys.modules['rclpy'] = mock_rclpy
sys.modules['rclpy.node'] = mock_rclpy.node

# Mock message types
sys.modules['sensor_msgs'] = MagicMock()
sys.modules['sensor_msgs.msg'] = MagicMock()
sys.modules['std_msgs'] = MagicMock()
sys.modules['std_msgs.msg'] = MagicMock()

# Mock other dependencies
sys.modules['cv_bridge'] = MagicMock()
sys.modules['cv2'] = MagicMock()
sys.modules['google'] = MagicMock()
sys.modules['google.generativeai'] = MagicMock()
sys.modules['PIL'] = MagicMock()
sys.modules['PIL.Image'] = MagicMock()

# --------------------------------------------------------------------------------
# 3. IMPORT TARGET MODULE
# --------------------------------------------------------------------------------
# Add the package root to sys.path so we can import dangcorp
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from dangcorp.reasoning_agent import ReasoningAgent

# --------------------------------------------------------------------------------
# 4. TEST CASE
# --------------------------------------------------------------------------------

class TestReasoningAgent(unittest.TestCase):

    def setUp(self):
        """Runs before every test method."""
        # Because we are mocking the module level imports, we need to be careful.
        # ReasoningAgent is already imported with mocked dependencies.
        self.agent = ReasoningAgent()

        # Manually attach a mock model since __init__ might fail or we want control
        self.agent.model = MagicMock()

        # Mock the publisher to inspect calls
        self.agent.publisher_ = MagicMock()

        # Set a dummy image
        self.agent.latest_image = MagicMock() # Represents a CV2 image (numpy array)

    def test_trigger_logic_success(self):
        """Test that receiving a trigger calls consult_gemini and publishes result."""

        # 1. Setup Gemini Mock Response
        mock_response = MagicMock()
        mock_response.text = '{"threat_detected": true, "type": "fire", "action": "spray", "confidence": 0.99}'
        self.agent.model.generate_content.return_value = mock_response

        # 2. Create a Mock Trigger Message
        trigger_msg = MagicMock()
        trigger_msg.data = True

        # 3. Call the callback directly
        self.agent.trigger_callback(trigger_msg)

        # 4. Verify Gemini was called
        self.agent.model.generate_content.assert_called_once()

        # 5. Verify Result was Published
        self.agent.publisher_.publish.assert_called_once()
        args, _ = self.agent.publisher_.publish.call_args
        msg = args[0]
        self.assertIn('spray', msg.data)
        self.assertIn('fire', msg.data)

    def test_trigger_logic_no_image(self):
        """Test that trigger is ignored if no image is available."""
        self.agent.latest_image = None # Reset image

        trigger_msg = MagicMock()
        trigger_msg.data = True

        self.agent.trigger_callback(trigger_msg)

        # Verify Gemini NOT called
        self.agent.model.generate_content.assert_not_called()

    def test_json_cleanup(self):
        """Test that markdown is stripped from JSON."""
        # Setup Gemini Mock Response with Markdown
        mock_response = MagicMock()
        mock_response.text = '```json\n{"threat_detected": false}\n```'
        self.agent.model.generate_content.return_value = mock_response

        # Call consult_gemini directly
        result = self.agent.consult_gemini(MagicMock())

        self.assertIsNotNone(result)
        self.assertFalse(result['threat_detected'])

if __name__ == '__main__':
    unittest.main()
