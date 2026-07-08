import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
import base64

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)
        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                self.get_logger().error(f"Expected dict, got {type(data).__name__}")
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        # Mock Twilio/API call
        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")

        message = f"Threat detected: {threat_type}. Action taken: {action}."
        self.get_logger().warn(f"Message: {message}")

        # Simulate an external API call (e.g., Twilio SMS API)
        try:
            # Construct dummy URL and headers
            url = "https://api.example.com/alerts"

            # Using urllib.parse.quote for proper URL encoding as per instructions
            data_encoded = urllib.parse.urlencode({
                "To": "+1234567890",
                "From": "+0987654321",
                "Body": message
            }).encode('utf-8')

            req = urllib.request.Request(url, data=data_encoded)

            # Add basic authentication mock
            auth = base64.b64encode(b"ACCOUNT_SID:AUTH_TOKEN").decode('utf-8')
            req.add_header("Authorization", f"Basic {auth}")

            # We don't actually send the request to avoid blocking/errors, just log it
            self.get_logger().info(f"Mocked external API request created for {url}")

        except Exception as e:
            self.get_logger().error(f"Failed to create external API request: {e}")

        self.get_logger().warn(f"!!! ALERT SENT !!!")

def main(args=None):
    rclpy.init(args=args)
    node = CloudReporter()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
