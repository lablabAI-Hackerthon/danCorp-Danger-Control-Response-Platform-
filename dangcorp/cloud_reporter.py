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
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)

        self.declare_parameter('twilio_account_sid', os.environ.get('TWILIO_ACCOUNT_SID', ''))
        self.declare_parameter('twilio_auth_token', os.environ.get('TWILIO_AUTH_TOKEN', ''))
        self.declare_parameter('twilio_from_number', os.environ.get('TWILIO_FROM_NUMBER', ''))
        self.declare_parameter('twilio_to_number', os.environ.get('TWILIO_TO_NUMBER', ''))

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

        account_sid = self.get_parameter('twilio_account_sid').value
        auth_token = self.get_parameter('twilio_auth_token').value
        from_num = self.get_parameter('twilio_from_number').value
        to_num = self.get_parameter('twilio_to_number').value

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: {to_num or 'Authorities/Owner'}")
        self.get_logger().warn(f"Message: {message_body}")

        if account_sid and auth_token and from_num and to_num:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

                auth_string = f"{account_sid}:{auth_token}"
                auth_b64 = base64.b64encode(auth_string.encode('ascii')).decode('ascii')

                data_encoded = urllib.parse.urlencode({
                    'To': to_num,
                    'From': from_num,
                    'Body': message_body
                }).encode('utf-8')

                req = urllib.request.Request(url, data=data_encoded, method='POST')
                req.add_header('Authorization', f'Basic {auth_b64}')
                req.add_header('Content-Type', 'application/x-www-form-urlencoded')

                with urllib.request.urlopen(req) as response:
                    self.get_logger().info(f"Twilio API Response: {response.status}")
                self.get_logger().warn(f"!!! ALERT SENT VIA TWILIO !!!")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio alert: {e}")
        else:
            self.get_logger().warn(f"Twilio parameters missing. Alert simulated.")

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
