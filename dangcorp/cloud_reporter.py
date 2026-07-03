import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse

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
                self.get_logger().error('Alert JSON must be a dictionary')
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        # Format payload using standard library
        encoded_threat = urllib.parse.quote(str(threat_type))
        encoded_action = urllib.parse.quote(str(action))

        # Mock Twilio/API call structure setup
        url = f"https://api.example.com/alerts?threat={encoded_threat}&action={encoded_action}"
        req = urllib.request.Request(url, method='POST')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Mocking request to: {url}")
        self.get_logger().warn(f"Message: Threat detected: {threat_type}. Action taken: {action}.")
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
