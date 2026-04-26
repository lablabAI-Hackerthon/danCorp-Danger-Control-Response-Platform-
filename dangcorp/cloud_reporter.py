import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import os
import urllib.request
import urllib.parse
import base64

def sanitize_log_input(data):
    if isinstance(data, str):
        return data.replace('\n', ' ').replace('\r', ' ')
    return data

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

        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_num = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_num = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn("!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn("To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message_body}")

        if account_sid and auth_token and from_num and to_num:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
            data_payload = urllib.parse.urlencode({'To': to_num, 'From': from_num, 'Body': message_body}).encode()

            req = urllib.request.Request(url, data=data_payload)
            auth_string = f"{account_sid}:{auth_token}"
            base64_auth = base64.b64encode(auth_string.encode()).decode('utf-8')
            req.add_header('Authorization', f'Basic {base64_auth}')

            try:
                urllib.request.urlopen(req)
                self.get_logger().warn("!!! ALERT SENT via Twilio !!!")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio alert: {e}")
        else:
            self.get_logger().warn("!!! ALERT SENT (Simulated - Twilio params missing) !!!")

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
