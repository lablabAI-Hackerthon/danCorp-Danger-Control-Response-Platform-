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

        # Declare parameters with environment variable fallbacks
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
            if not isinstance(data, dict):
                self.get_logger().error('Failed to decode command JSON')
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        # Real Twilio API call logic
        account_sid = self.get_parameter('twilio_account_sid').value
        auth_token = self.get_parameter('twilio_auth_token').value
        from_number = self.get_parameter('twilio_from_number').value
        to_number = self.get_parameter('twilio_to_number').value

        message_body = f"Dangcorp Alert: Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn("!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: {to_number or 'Authorities/Owner'}")
        self.get_logger().warn(f"Message: {message_body}")

        if not all([account_sid, auth_token, from_number, to_number]):
            self.get_logger().warn("Twilio credentials not fully configured. Simulating alert.")
            self.get_logger().warn("!!! ALERT SENT (Simulated) !!!")
            return

        url = f"https://api.twilio.com/2010-04-01/Accounts/{account_sid}/Messages.json"

        payload = {
            'To': to_number,
            'From': from_number,
            'Body': message_body
        }
        data_encoded = urllib.parse.urlencode(payload).encode('utf-8')

        # Basic Auth
        auth_str = f"{account_sid}:{auth_token}"
        auth_bytes = auth_str.encode('ascii')
        base64_bytes = base64.b64encode(auth_bytes)
        base64_auth = base64_bytes.decode('ascii')

        req = urllib.request.Request(url, data=data_encoded, method='POST')
        req.add_header('Authorization', f"Basic {base64_auth}")
        req.add_header('Content-Type', 'application/x-www-form-urlencoded')

        try:
            with urllib.request.urlopen(req) as response:
                response_data = response.read()
                self.get_logger().info(f"Twilio API Response: {response.status}")
                self.get_logger().warn("!!! ALERT SENT !!!")
        except Exception as e:
            self.get_logger().error(f"Failed to send alert via Twilio: {e}")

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
