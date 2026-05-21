import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.error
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

        self.declare_parameter('twilio_account_sid', os.environ.get('TWILIO_ACCOUNT_SID', ''))
        self.declare_parameter('twilio_auth_token', os.environ.get('TWILIO_AUTH_TOKEN', ''))
        self.declare_parameter('twilio_from_number', os.environ.get('TWILIO_FROM_NUMBER', ''))
        self.declare_parameter('twilio_to_number', os.environ.get('TWILIO_TO_NUMBER', ''))

        self.account_sid = self.get_parameter('twilio_account_sid').value
        self.auth_token = self.get_parameter('twilio_auth_token').value
        self.from_number = self.get_parameter('twilio_from_number').value
        self.to_number = self.get_parameter('twilio_to_number').value

        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        if self.account_sid and self.auth_token and self.from_number and self.to_number:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"

            data_encoded = urllib.parse.urlencode({
                'To': self.to_number,
                'From': self.from_number,
                'Body': message_body
            }).encode()

            req = urllib.request.Request(url, data=data_encoded)
            auth_string = f"{self.account_sid}:{self.auth_token}"
            auth_bytes = auth_string.encode('ascii')
            base64_bytes = base64.b64encode(auth_bytes)
            base64_string = base64_bytes.decode('ascii')

            req.add_header("Authorization", f"Basic {base64_string}")

            try:
                urllib.request.urlopen(req)
                self.get_logger().info(f"Twilio SMS sent to {self.to_number}")
            except urllib.error.URLError as e:
                 self.get_logger().error(f"Failed to send Twilio SMS: {e}")

        else:
            self.get_logger().warn(f"To: Authorities/Owner")
            self.get_logger().warn(f"Message: {message_body}")
            self.get_logger().warn(f"!!! ALERT SENT (Simulated - Twilio not configured) !!!")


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
