import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import base64
import os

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
            self.get_logger().error('Failed to decode alert JSON')

    def send_alert(self, data):
        threat_type = sanitize_log_input(data.get('type'))
        action = sanitize_log_input(data.get('action'))

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: Threat detected: {threat_type}. Action taken: {action}.")

        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        if account_sid and auth_token and from_number and to_number:
            try:
                import urllib.parse
                url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
                auth = base64.b64encode(f"{account_sid}:{auth_token}".encode('ascii')).decode('ascii')
                headers = {
                    'Authorization': f'Basic {auth}',
                    'Content-Type': 'application/x-www-form-urlencoded'
                }
                body = f"To={urllib.parse.quote(to_number)}&From={urllib.parse.quote(from_number)}&Body={urllib.parse.quote(f'Threat detected: {threat_type}. Action taken: {action}.')}"
                req = urllib.request.Request(url, data=body.encode('ascii'), headers=headers, method='POST')
                with urllib.request.urlopen(req) as response:
                    if response.status in [200, 201]:
                        self.get_logger().info("Twilio SMS alert sent successfully.")
                    else:
                        self.get_logger().error(f"Failed to send Twilio SMS. Status: {response.status}")
            except Exception as e:
                self.get_logger().error(f"Error sending Twilio SMS: {e}")
        else:
            self.get_logger().warn("Twilio credentials not fully configured. Skipping real SMS.")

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
