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
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)

        self.declare_parameter('twilio_account_sid', os.environ.get('TWILIO_ACCOUNT_SID', ''))
        self.declare_parameter('twilio_auth_token', os.environ.get('TWILIO_AUTH_TOKEN', ''))
        self.declare_parameter('twilio_from_number', os.environ.get('TWILIO_FROM_NUMBER', ''))
        self.declare_parameter('twilio_to_number', os.environ.get('TWILIO_TO_NUMBER', ''))

        self.account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        self.auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        self.from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        self.to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value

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
        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: {self.to_number if self.to_number else 'Authorities/Owner'}")
        self.get_logger().warn(f"Message: {message_body}")

        if self.account_sid and self.auth_token and self.from_number and self.to_number:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{self.account_sid}/Messages.json"
                auth = base64.b64encode(f"{self.account_sid}:{self.auth_token}".encode('utf-8')).decode('utf-8')

                payload = urllib.parse.urlencode({
                    'To': self.to_number,
                    'From': self.from_number,
                    'Body': message_body
                }).encode('utf-8')

                req = urllib.request.Request(url, data=payload, method='POST')
                req.add_header('Authorization', f'Basic {auth}')
                req.add_header('Content-Type', 'application/x-www-form-urlencoded')

                with urllib.request.urlopen(req) as response:
                    if response.status == 201:
                        self.get_logger().info("Twilio alert sent successfully.")
                    else:
                        self.get_logger().error(f"Failed to send Twilio alert. Status: {response.status}")
            except Exception as e:
                self.get_logger().error(f"Error sending Twilio alert: {e}")
        else:
            self.get_logger().warn("Twilio credentials not fully configured. Mock alert sent.")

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
