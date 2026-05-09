import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
import base64
import os
from dangcorp.utils import sanitize_log_input

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')

        # Twilio parameters
        self.declare_parameter('twilio_account_sid', os.environ.get('TWILIO_ACCOUNT_SID', ''))
        self.declare_parameter('twilio_auth_token', os.environ.get('TWILIO_AUTH_TOKEN', ''))
        self.declare_parameter('twilio_from_number', os.environ.get('TWILIO_FROM_NUMBER', ''))
        self.declare_parameter('twilio_to_number', os.environ.get('TWILIO_TO_NUMBER', ''))

        self.twilio_account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        self.twilio_auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        self.twilio_from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        self.twilio_to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)
        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = sanitize_log_input(data.get('type', 'Unknown'))
        action = sanitize_log_input(data.get('action', 'Unknown'))

        # Mock Twilio/API call logging
        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        message_body = f"Threat detected: {threat_type}. Action taken: {action}."
        self.get_logger().warn(f"Message: {message_body}")
        self.get_logger().warn(f"!!! ALERT SENT !!!")

        # Actual Twilio SMS logic
        if self.twilio_account_sid and self.twilio_auth_token and self.twilio_from_number and self.twilio_to_number:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{self.twilio_account_sid}/Messages.json"
                data = urllib.parse.urlencode({
                    'To': self.twilio_to_number,
                    'From': self.twilio_from_number,
                    'Body': message_body
                }).encode('utf-8')

                req = urllib.request.Request(url, data=data)

                auth_str = f"{self.twilio_account_sid}:{self.twilio_auth_token}"
                b64_auth_str = base64.b64encode(auth_str.encode('utf-8')).decode('utf-8')
                req.add_header('Authorization', f'Basic {b64_auth_str}')

                with urllib.request.urlopen(req) as response:
                    res_body = response.read()
                    self.get_logger().info(f"Twilio API Response: {res_body.decode('utf-8')}")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio SMS: {e}")
        else:
            self.get_logger().warn("Twilio credentials missing; skipping actual SMS sending.")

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
