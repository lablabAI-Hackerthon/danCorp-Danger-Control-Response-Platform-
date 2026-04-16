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
        threat_type = data.get('type')
        action = data.get('action')

        msg_body = f"Dangcorp Alert! Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {msg_body}")

        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_num = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_num = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        if account_sid and auth_token and from_num and to_num:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
                data_post = urllib.parse.urlencode({
                    'To': to_num,
                    'From': from_num,
                    'Body': msg_body
                }).encode('utf-8')

                auth_str = f"{account_sid}:{auth_token}"
                auth_bytes = auth_str.encode('ascii')
                b64_auth = base64.b64encode(auth_bytes).decode('ascii')

                req = urllib.request.Request(url, data=data_post)
                req.add_header('Authorization', f'Basic {b64_auth}')

                with urllib.request.urlopen(req) as response:
                    res_body = response.read()
                    self.get_logger().info(f"Twilio SMS Sent Successfully.")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio SMS: {e}")
        else:
             self.get_logger().warn("Twilio credentials missing. Skipped sending real SMS.")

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
