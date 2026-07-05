import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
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

            if not isinstance(data, dict):
                self.get_logger().error('Alert data is not a valid JSON object')
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode alert JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        message = f"Threat detected: {threat_type}. Action taken: {action}."

        # Mock Twilio/API call using standard library
        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message}")

        try:
            # Example API interaction setup using urllib
            url = "https://api.twilio.com/2010-04-01/Accounts/AC_mock/Messages.json"
            encoded_message = urllib.parse.quote(message)
            data_bytes = f"Body={encoded_message}&From=+1234567890&To=+0987654321".encode('utf-8')

            req = urllib.request.Request(url, data=data_bytes, method="POST")

            # Basic Auth setup
            auth_str = "mock_sid:mock_token"
            auth_bytes = auth_str.encode('ascii')
            base64_bytes = base64.b64encode(auth_bytes)
            base64_str = base64_bytes.decode('ascii')
            req.add_header('Authorization', f'Basic {base64_str}')
            req.add_header('Content-Type', 'application/x-www-form-urlencoded')

            # In a real environment, you'd execute: urllib.request.urlopen(req)
            # We mock the successful sending log here.
            self.get_logger().info(f"API Request prepared: POST {url}")

        except Exception as e:
            self.get_logger().error(f"Failed to prepare API request: {e}")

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
