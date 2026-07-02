import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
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

    def alert_callback(self, msg):
        try:
            data = json.loads(msg.data)
            if not isinstance(data, dict):
                self.get_logger().error('Failed to process alert: JSON must be a dictionary')
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        message = f"Threat detected: {threat_type}. Action taken: {action}."

        # Mock Twilio/API call using urllib and quoting for proper encoding
        encoded_message = urllib.parse.quote(message)
        url = f"https://api.example.com/alert?msg={encoded_message}"

        # Basic authentication block example
        req = urllib.request.Request(url)
        # Assuming you'd have auth logic like:
        # base64string = base64.b64encode(b'username:password').decode('ascii')
        # req.add_header("Authorization", "Basic %s" % base64string)

        try:
            # In a real environment, we'd actually send the request.
            # urllib.request.urlopen(req)
            pass
        except Exception as e:
            self.get_logger().error(f"Failed to send alert via API: {e}")

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message}")
        self.get_logger().warn(f"URL Encoded Example: {url}")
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
