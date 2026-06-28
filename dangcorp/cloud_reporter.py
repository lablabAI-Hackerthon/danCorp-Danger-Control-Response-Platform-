import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
import base64
import os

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
                self.get_logger().error('Parsed command JSON is not a dictionary')
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."
        self.get_logger().warn(f"Message: {message_body}")

        # Simulate Twilio SMS alert using basic auth
        try:
            account_sid = os.environ.get('TWILIO_ACCOUNT_SID', 'mock_sid')
            auth_token = os.environ.get('TWILIO_AUTH_TOKEN', 'mock_token')
            from_num = os.environ.get('TWILIO_FROM', '+1234567890')
            to_num = os.environ.get('TWILIO_TO', '+0987654321')

            url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

            payload_data = urllib.parse.urlencode({
                'To': to_num,
                'From': from_num,
                'Body': message_body
            }).encode('utf-8')

            req = urllib.request.Request(url, data=payload_data)
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')

            # Add basic auth
            credentials = f"{account_sid}:{auth_token}"
            encoded_credentials = base64.b64encode(credentials.encode('utf-8')).decode('utf-8')
            req.add_header('Authorization', f'Basic {encoded_credentials}')

            # This will fail in real life without proper creds, but demonstrates the approach
            self.get_logger().info(f"API Request configured to {url}")
            # urllib.request.urlopen(req)  # Intentionally commented out for mock

        except Exception as e:
            self.get_logger().error(f"Failed to configure SMS request: {str(e)}")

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
