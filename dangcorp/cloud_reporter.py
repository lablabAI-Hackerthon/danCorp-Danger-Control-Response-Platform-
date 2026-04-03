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
        text = str(text)
    return text.replace('\n', ' ').replace('\r', ' ')

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)

        self.declare_parameter('twilio_account_sid', os.environ.get("TWILIO_ACCOUNT_SID", ""))
        self.declare_parameter('twilio_auth_token', os.environ.get("TWILIO_AUTH_TOKEN", ""))
        self.declare_parameter('twilio_from_number', os.environ.get("TWILIO_FROM_NUMBER", ""))
        self.declare_parameter('twilio_to_number', os.environ.get("TWILIO_TO_NUMBER", ""))

        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type', 'Unknown Threat')
        action = data.get('action', 'No action specified')

        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {sanitize_log_input(message_body)}")

        if account_sid and auth_token and from_number and to_number:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
            data_to_send = urllib.parse.urlencode({
                'From': from_number,
                'To': to_number,
                'Body': message_body
            }).encode()

            auth_string = f"{account_sid}:{auth_token}"
            auth_base64 = base64.b64encode(auth_string.encode()).decode()

            req = urllib.request.Request(url, data=data_to_send)
            req.add_header('Authorization', f'Basic {auth_base64}')

            try:
                with urllib.request.urlopen(req) as response:
                    res_body = response.read()
                    self.get_logger().info(f"Twilio API Response: {sanitize_log_input(res_body.decode('utf-8'))}")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio alert: {e}")
        else:
            self.get_logger().warn("Twilio credentials incomplete. Skipping real API call.")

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
