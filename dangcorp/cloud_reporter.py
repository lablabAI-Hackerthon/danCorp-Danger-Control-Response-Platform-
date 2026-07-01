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
        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if isinstance(data, dict):
                if data.get('threat_detected'):
                    self.send_alert(data)
            else:
                self.get_logger().error('Parsed command data is not a dictionary')
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."
        self.get_logger().warn(f"Message: {message_body}")

        # Execute actual API call (Twilio) using urllib
        twilio_account_sid = os.environ.get('TWILIO_ACCOUNT_SID')
        twilio_auth_token = os.environ.get('TWILIO_AUTH_TOKEN')
        twilio_from_number = os.environ.get('TWILIO_FROM_NUMBER')
        twilio_to_number = os.environ.get('TWILIO_TO_NUMBER')

        if twilio_account_sid and twilio_auth_token and twilio_from_number and twilio_to_number:
            url = f"https://api.twilio.com/2010-04-01/Accounts/{twilio_account_sid}/Messages.json"

            payload = urllib.parse.urlencode({
                'To': twilio_to_number,
                'From': twilio_from_number,
                'Body': message_body
            }).encode('utf-8')

            req = urllib.request.Request(url, data=payload, method='POST')

            # Basic Auth
            auth_str = f"{twilio_account_sid}:{twilio_auth_token}"
            auth_b64 = base64.b64encode(auth_str.encode('ascii')).decode('ascii')
            req.add_header('Authorization', f'Basic {auth_b64}')

            try:
                with urllib.request.urlopen(req) as response:
                    res_body = response.read()
                    self.get_logger().info(f"Twilio API Response: {res_body}")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio alert: {e}")
        else:
            self.get_logger().warn("Twilio credentials missing. Skipping actual SMS.")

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
