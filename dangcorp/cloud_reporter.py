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
        text = str(text)
    return text.replace('\n', ' ').replace('\r', ' ')

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')

        self.declare_parameter('twilio_account_sid', os.environ.get("TWILIO_ACCOUNT_SID", ""))
        self.declare_parameter('twilio_auth_token', os.environ.get("TWILIO_AUTH_TOKEN", ""))
        self.declare_parameter('twilio_from_number', os.environ.get("TWILIO_FROM_NUMBER", ""))
        self.declare_parameter('twilio_to_number', os.environ.get("TWILIO_TO_NUMBER", ""))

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
            self.get_logger().error(f'Failed to decode command JSON: {e}')

    def send_alert(self, data):
        threat_type = sanitize_log_input(data.get('type'))
        action = sanitize_log_input(data.get('action'))

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn("!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn("To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message_body}")

        if not all([self.twilio_account_sid, self.twilio_auth_token, self.twilio_from_number, self.twilio_to_number]):
            self.get_logger().warn("Twilio credentials missing. Skipping real SMS.")
            return

        url = f"https://api.twilio.com/2010-04-01/Accounts/{self.twilio_account_sid}/Messages.json"

        data_payload = urllib.parse.urlencode({
            'To': self.twilio_to_number,
            'From': self.twilio_from_number,
            'Body': message_body
        }).encode()

        auth_str = f"{self.twilio_account_sid}:{self.twilio_auth_token}"
        auth_bytes = auth_str.encode('ascii')
        base64_bytes = base64.b64encode(auth_bytes)
        base64_str = base64_bytes.decode('ascii')

        req = urllib.request.Request(url, data=data_payload)
        req.add_header('Authorization', f'Basic {base64_str}')

        try:
            with urllib.request.urlopen(req) as response:
                if response.status in (200, 201):
                    self.get_logger().info("SMS sent successfully.")
                else:
                    self.get_logger().error(f"Failed to send SMS, status code: {response.status}")
        except Exception as e:
            self.get_logger().error(f"Failed to send SMS exception: {e}")

        self.get_logger().warn("!!! ALERT SENT !!!")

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
