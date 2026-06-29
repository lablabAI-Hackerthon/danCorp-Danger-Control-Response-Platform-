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
                self.get_logger().error('Parsed alert JSON is not a dictionary')
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type', 'Unknown')
        action = data.get('action', 'Unknown')

        message = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message}")

        # External API call
        api_url = os.environ.get("ALERT_API_URL", "http://example.com/alert")
        try:
            encoded_message = urllib.parse.quote(message)
            url = f"{api_url}?message={encoded_message}"
            req = urllib.request.Request(url)

            # Add basic auth if configured
            auth = os.environ.get("ALERT_API_AUTH")
            if auth:
                import base64
                base64string = base64.b64encode(auth.encode('utf-8')).decode('utf-8')
                req.add_header("Authorization", "Basic %s" % base64string)

            with urllib.request.urlopen(req, timeout=5) as response:
                if response.status == 200:
                    self.get_logger().warn(f"!!! ALERT SENT VIA API !!!")
                else:
                    self.get_logger().error(f"Failed to send alert via API. Status: {response.status}")
        except Exception as e:
            self.get_logger().error(f"Error sending external alert: {e}")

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
