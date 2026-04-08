import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import os
import urllib.request
import urllib.parse
import base64

def sanitize_log_input(text):
    if not isinstance(text, str):
        return text
    return text.replace('\n', ' ').replace('\r', ' ')

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)

        self.declare_parameter('twilio_account_sid', '')
        self.declare_parameter('twilio_auth_token', '')
        self.declare_parameter('twilio_from_number', '')
        self.declare_parameter('twilio_to_number', '')

        self.account_sid = self.get_parameter('twilio_account_sid').value or os.environ.get('TWILIO_ACCOUNT_SID')
        self.auth_token = self.get_parameter('twilio_auth_token').value or os.environ.get('TWILIO_AUTH_TOKEN')
        self.from_number = self.get_parameter('twilio_from_number').value or os.environ.get('TWILIO_FROM_NUMBER')
        self.to_number = self.get_parameter('twilio_to_number').value or os.environ.get('TWILIO_TO_NUMBER')

        if not all([self.account_sid, self.auth_token, self.from_number, self.to_number]):
            self.get_logger().warn('Twilio credentials not fully configured. Using mock alerts.')
            self.twilio_configured = False
        else:
            self.twilio_configured = True

        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode alert JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        msg_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {sanitize_log_input(msg_body)}")

        if self.twilio_configured:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
                data_encoded = urllib.parse.urlencode({
                    'To': self.to_number,
                    'From': self.from_number,
                    'Body': msg_body
                }).encode('ascii')

                req = urllib.request.Request(url, data=data_encoded, method='POST')
                auth_str = f"{self.account_sid}:{self.auth_token}"
                auth_bytes = auth_str.encode('ascii')
                base64_bytes = base64.b64encode(auth_bytes)
                base64_str = base64_bytes.decode('ascii')
                req.add_header("Authorization", f"Basic {base64_str}")

                with urllib.request.urlopen(req) as response:
                    if response.status in [200, 201]:
                         self.get_logger().info("Twilio alert sent successfully.")
                    else:
                         self.get_logger().error(f"Failed to send Twilio alert. Status code: {response.status}")
            except Exception as e:
                self.get_logger().error(f"Error sending Twilio alert: {e}")
        else:
            self.get_logger().warn(f"!!! ALERT SENT (MOCK) !!!")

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
