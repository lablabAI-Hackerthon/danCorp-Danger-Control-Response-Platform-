import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
import base64
import os

class CloudReporter(Node):
    def __init__(self):
        super().__init__('cloud_reporter')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.alert_callback,
            10)
        self.get_logger().info('Cloud Reporter Started. Ready to send alerts...')

        # Twilio settings placeholder
        self.twilio_account_sid = os.environ.get("TWILIO_ACCOUNT_SID", "mock_sid")
        self.twilio_auth_token = os.environ.get("TWILIO_AUTH_TOKEN", "mock_token")
        self.twilio_from_number = os.environ.get("TWILIO_FROM_NUMBER", "+1234567890")
        self.twilio_to_number = os.environ.get("TWILIO_TO_NUMBER", "+0987654321")

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)

            if not isinstance(data, dict):
                self.get_logger().error('Failed to decode command JSON: Not a dictionary')
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message_body}")

        # Send actual Twilio SMS using urllib
        if self.twilio_account_sid != "mock_sid" and self.twilio_auth_token != "mock_token":
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{self.twilio_account_sid}/Messages.json"

                auth_string = f"{self.twilio_account_sid}:{self.twilio_auth_token}"
                encoded_auth_string = base64.b64encode(auth_string.encode('utf-8')).decode('utf-8')

                headers = {
                    'Authorization': f'Basic {encoded_auth_string}',
                    'Content-Type': 'application/x-www-form-urlencoded'
                }

                payload = {
                    'To': self.twilio_to_number,
                    'From': self.twilio_from_number,
                    'Body': message_body
                }
                data_encoded = urllib.parse.urlencode(payload).encode('utf-8')

                req = urllib.request.Request(url, data=data_encoded, headers=headers, method='POST')

                with urllib.request.urlopen(req) as response:
                    response_data = response.read().decode('utf-8')
                    self.get_logger().info(f"Twilio API response: {response.status}")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio SMS: {e}")
        else:
            self.get_logger().info("Twilio credentials not set, skipping actual API call.")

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
