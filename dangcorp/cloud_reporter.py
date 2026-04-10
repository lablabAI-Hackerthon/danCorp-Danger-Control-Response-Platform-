import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import os
import urllib.request
import urllib.parse
import base64

def sanitize_log_input(text):
    if text is None:
        return ""
    return str(text).replace('\n', ' ').replace('\r', ' ')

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
        threat_type = sanitize_log_input(data.get('type'))
        action = sanitize_log_input(data.get('action'))

        # Twilio API call
        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: Threat detected: {threat_type}. Action taken: {action}.")

        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        if not account_sid or not auth_token or not from_number or not to_number:
            self.get_logger().error('Twilio credentials not fully configured. Skipping actual SMS.')
            return

        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

        payload = urllib.parse.urlencode({
            'To': to_number,
            'From': from_number,
            'Body': f"Dangcorp Alert: Threat detected: {threat_type}. Action taken: {action}."
        }).encode('utf-8')

        req = urllib.request.Request(url, data=payload, method='POST')

        auth_string = f"{account_sid}:{auth_token}"
        base64_auth = base64.b64encode(auth_string.encode('ascii')).decode('ascii')
        req.add_header('Authorization', f'Basic {base64_auth}')

        try:
            with urllib.request.urlopen(req) as response:
                if response.status in [200, 201]:
                    self.get_logger().info('Successfully sent SMS via Twilio')
                else:
                    self.get_logger().error(f'Twilio API returned status: {response.status}')
        except Exception as e:
            self.get_logger().error(f'Failed to send SMS via Twilio: {str(e)}')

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
