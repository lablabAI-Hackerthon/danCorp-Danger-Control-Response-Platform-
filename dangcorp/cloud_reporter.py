import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import os
import urllib.request
import urllib.parse
import base64

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')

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
        except json.JSONDecodeError as e:
            self.get_logger().error(f"Failed to decode command JSON: {e}")

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message_body}")

        if not all([self.twilio_account_sid, self.twilio_auth_token, self.twilio_from_number, self.twilio_to_number]):
            self.get_logger().warn("Twilio credentials missing. Alert logged locally but not sent.")
            return

        try:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{self.twilio_account_sid}/Messages.json"

            data_to_send = {
                'To': self.twilio_to_number,
                'From': self.twilio_from_number,
                'Body': message_body
            }
            data_encoded = urllib.parse.urlencode(data_to_send).encode('utf-8')

            auth_string = f"{self.twilio_account_sid}:{self.twilio_auth_token}"
            auth_bytes = auth_string.encode('utf-8')
            base64_auth_bytes = base64.b64encode(auth_bytes)
            base64_auth_string = base64_auth_bytes.decode('utf-8')

            request = urllib.request.Request(url, data=data_encoded)
            request.add_header("Authorization", f"Basic {base64_auth_string}")

            with urllib.request.urlopen(request) as response:
                if response.getcode() == 201:
                    self.get_logger().warn("!!! ALERT SENT VIA TWILIO !!!")
                else:
                    self.get_logger().error(f"Twilio API returned code: {response.getcode()}")
        except Exception as e:
            self.get_logger().error(f"Failed to send Twilio alert: {e}")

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