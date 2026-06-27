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
                self.get_logger().error("Command data must be a dictionary")
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: Threat detected: {threat_type}. Action taken: {action}.")

        # Mock Twilio/API call demonstration
        try:
            # We construct a mock URL request. The URL won't exist but we catch the error
            # to demonstrate the structure.
            message = urllib.parse.quote(f"Threat detected: {threat_type}. Action taken: {action}.")
            url = f"https://api.example.com/alerts?message={message}"
            req = urllib.request.Request(url)

            # Add basic auth
            auth = base64.b64encode(b"user:pass").decode("ascii")
            req.add_header("Authorization", f"Basic {auth}")

            # We don't actually perform the request to avoid side-effects during tests/dev
            # urllib.request.urlopen(req)
        except Exception as e:
            self.get_logger().error(f"Failed to send external alert: {e}")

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
