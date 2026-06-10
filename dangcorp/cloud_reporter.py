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
        self.get_logger().warn("!!! SENDING EXTERNAL ALERT !!!")

        sid = self.get_parameter('twilio_account_sid').get_parameter_value().string_value
        token = self.get_parameter('twilio_auth_token').get_parameter_value().string_value
        from_num = self.get_parameter('twilio_from_number').get_parameter_value().string_value
        to_num = self.get_parameter('twilio_to_number').get_parameter_value().string_value

        if not sid or not token or not from_num or not to_num:
            self.get_logger().error("Twilio parameters not fully configured. Mocking API call...")
            self.get_logger().warn(f"To: Authorities/Owner")
            self.get_logger().warn(f"Message: {msg_body}")
            self.get_logger().warn("!!! ALERT SENT (MOCKED) !!!")
            return

        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"

        # Prepare POST data
        data_encoded = urllib.parse.urlencode({
            'From': from_num,
            'To': to_num,
            'Body': msg_body
        }).encode('ascii')

        req = urllib.request.Request(url, data=data_encoded, method='POST')

        # Basic Auth
        auth_str = f"{sid}:{token}"
        auth_b64 = base64.b64encode(auth_str.encode('ascii')).decode('ascii')
        req.add_header('Authorization', f"Basic {auth_b64}")

        try:
            with urllib.request.urlopen(req) as response:
                if response.status in (200, 201):
                    self.get_logger().warn("!!! ALERT SENT VIA TWILIO !!!")
                else:
                    self.get_logger().error(f"Twilio API failed with status {response.status}")
        except Exception as e:
            self.get_logger().error(f"Twilio API call failed: {str(e)}")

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
