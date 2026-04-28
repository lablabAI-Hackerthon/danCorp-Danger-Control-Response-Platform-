import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
import base64
import os

def sanitize_log_input(text):
    if not isinstance(text, str):
        return text
    return text.replace('\n', ' ').replace('\r', ' ')

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')

        self.declare_parameter('twilio_account_sid', '')
        self.declare_parameter('twilio_auth_token', '')
        self.declare_parameter('twilio_from_number', '')
        self.declare_parameter('twilio_to_number', '')

        self.account_sid = self.get_parameter('twilio_account_sid').value or os.environ.get('TWILIO_ACCOUNT_SID', '')
        self.auth_token = self.get_parameter('twilio_auth_token').value or os.environ.get('TWILIO_AUTH_TOKEN', '')
        self.from_number = self.get_parameter('twilio_from_number').value or os.environ.get('TWILIO_FROM_NUMBER', '')
        self.to_number = self.get_parameter('twilio_to_number').value or os.environ.get('TWILIO_TO_NUMBER', '')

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
        threat_type = sanitize_log_input(str(data.get('type')))
        action = sanitize_log_input(str(data.get('action')))

        alert_message = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn("!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn("To: Authorities/Owner")
        self.get_logger().warn(f"Message: {alert_message}")

        if self.account_sid and self.auth_token and self.from_number and self.to_number:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"

            data = urllib.parse.urlencode({
                'To': self.to_number,
                'From': self.from_number,
                'Body': alert_message
            }).encode('utf-8')

            auth_string = f"{self.account_sid}:{self.auth_token}"
            auth_bytes = auth_string.encode('ascii')
            base64_bytes = base64.b64encode(auth_bytes)
            base64_string = base64_bytes.decode('ascii')

            req = urllib.request.Request(url, data=data)
            req.add_header("Authorization", f"Basic {base64_string}")

            try:
                response = urllib.request.urlopen(req)
                self.get_logger().info(f"Twilio SMS sent successfully. Status code: {response.getcode()}")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio SMS: {e}")
        else:
            self.get_logger().warn("Twilio credentials missing. Alert logged locally only.")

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
