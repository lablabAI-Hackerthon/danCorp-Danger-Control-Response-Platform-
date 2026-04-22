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

        # Twilio parameters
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
        threat_type = data.get('type')
        action = data.get('action')

        sanitized_threat = sanitize_log_input(threat_type)
        sanitized_action = sanitize_log_input(action)

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: Threat detected: {sanitized_threat}. Action taken: {sanitized_action}.")

        # Send Twilio SMS
        account_sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        auth_token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_number = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_number = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        if account_sid and auth_token and from_number and to_number:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"
                body = f"Dangcorp Alert: Threat detected: {sanitized_threat}. Action taken: {sanitized_action}."
                data_payload = urllib.parse.urlencode({
                    'To': to_number,
                    'From': from_number,
                    'Body': body
                }).encode()

                req = urllib.request.Request(url, data=data_payload, method='POST')
                auth_str = f"{account_sid}:{auth_token}"
                b64_auth_str = base64.b64encode(auth_str.encode()).decode()
                req.add_header('Authorization', f'Basic {b64_auth_str}')

                with urllib.request.urlopen(req) as response:
                    if response.status in (200, 201):
                        self.get_logger().info("Twilio SMS sent successfully.")
                    else:
                        self.get_logger().error(f"Failed to send Twilio SMS. Status: {response.status}")
            except Exception as e:
                self.get_logger().error(f"Error sending Twilio SMS: {e}")
        else:
            self.get_logger().warn("Twilio credentials missing. SMS not sent.")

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
