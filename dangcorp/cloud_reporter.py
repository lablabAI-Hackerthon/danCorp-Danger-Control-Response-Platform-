import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import os
import urllib.request
import urllib.parse
import base64
from dangcorp.utils import sanitize_log_input

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')

        # Declare ROS 2 parameters with fallbacks to environment variables
        self.declare_parameter('twilio_account_sid', os.environ.get('TWILIO_ACCOUNT_SID', ''))
        self.declare_parameter('twilio_auth_token', os.environ.get('TWILIO_AUTH_TOKEN', ''))
        self.declare_parameter('twilio_from_number', os.environ.get('TWILIO_FROM_NUMBER', ''))
        self.declare_parameter('twilio_to_number', os.environ.get('TWILIO_TO_NUMBER', ''))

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
            self.get_logger().error('Failed to decode alert JSON')

    def send_alert(self, data):
        threat_type = sanitize_log_input(data.get('type'))
        action = sanitize_log_input(data.get('action'))

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message_body}")

        self.send_twilio_sms(message_body)

        self.get_logger().warn(f"!!! ALERT SENT !!!")

    def send_twilio_sms(self, message_body):
        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        if not all([account_sid, auth_token, from_number, to_number]):
            self.get_logger().warn("Twilio configuration incomplete. Skipping actual SMS sending.")
            return

        try:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

            data = urllib.parse.urlencode({
                'To': to_number,
                'From': from_number,
                'Body': message_body
            }).encode('utf-8')

            # Setup Basic Auth
            auth_string = f"{account_sid}:{auth_token}"
            auth_bytes = auth_string.encode('utf-8')
            base64_auth = base64.b64encode(auth_bytes).decode('utf-8')

            req = urllib.request.Request(url, data=data)
            req.add_header('Authorization', f'Basic {base64_auth}')

            with urllib.request.urlopen(req) as response:
                if response.getcode() == 201:
                    self.get_logger().info("Twilio SMS sent successfully.")
                else:
                    self.get_logger().error(f"Failed to send Twilio SMS. Status code: {response.getcode()}")
        except Exception as e:
            self.get_logger().error(f"Error sending Twilio SMS: {e}")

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
