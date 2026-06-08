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
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        msg_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {msg_body}")

        account_sid = self.get_parameter('twilio_account_sid').value
        auth_token = self.get_parameter('twilio_auth_token').value
        from_number = self.get_parameter('twilio_from_number').value
        to_number = self.get_parameter('twilio_to_number').value

        if account_sid and auth_token and from_number and to_number:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
                data_encoded = urllib.parse.urlencode({
                    'To': to_number,
                    'From': from_number,
                    'Body': msg_body
                }).encode('utf-8')

                req = urllib.request.Request(url, data=data_encoded)

                auth_string = f"{account_sid}:{auth_token}"
                base64_auth = base64.b64encode(auth_string.encode('utf-8')).decode('utf-8')
                req.add_header("Authorization", f"Basic {base64_auth}")

                with urllib.request.urlopen(req) as response:
                    res_data = response.read()
                    self.get_logger().info(f"Twilio Response: {res_data}")
                self.get_logger().warn(f"!!! ALERT SENT VIA TWILIO !!!")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio alert: {e}")
        else:
            self.get_logger().warn("Twilio credentials incomplete. Skipping real SMS.")
            self.get_logger().warn(f"!!! ALERT LOGGED (MOCK) !!!")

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
