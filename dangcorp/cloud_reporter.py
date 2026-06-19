import urllib.parse
import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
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
                self.get_logger().error('Failed to decode command JSON')
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")

        # Twilio API Call implementation
        account_sid = os.environ.get('TWILIO_ACCOUNT_SID', 'mock_sid')
        auth_token = os.environ.get('TWILIO_AUTH_TOKEN', 'mock_token')
        from_number = os.environ.get('TWILIO_FROM_NUMBER', '+1234567890')
        to_number = os.environ.get('TWILIO_TO_NUMBER', '+0987654321')

        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        # URL encode data
        data_encoded = f"To={to_number}&From={from_number}&Body={urllib.parse.quote(message_body)}".encode('utf-8')

        req = urllib.request.Request(url, data=data_encoded)
        req.add_header("Authorization", "Basic %s" % base64.b64encode(f"{account_sid}:{auth_token}".encode('utf-8')).decode('utf-8'))

        try:
            with urllib.request.urlopen(req) as response:
                if response.status == 201:
                    self.get_logger().warn(f"Twilio Alert Sent to {to_number}")
        except Exception as e:
            self.get_logger().error(f"Failed to send Twilio alert: {e}")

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
