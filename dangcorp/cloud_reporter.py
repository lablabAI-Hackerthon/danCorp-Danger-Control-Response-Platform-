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
                self.get_logger().error('Received JSON is not a dictionary. Skipping alert.')
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        # Properly encode parameters for external API interactions
        encoded_threat = urllib.parse.quote(str(threat_type))
        encoded_action = urllib.parse.quote(str(action))

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: Threat detected: {encoded_threat}. Action taken: {encoded_action}.")
        self.get_logger().warn(f"!!! ALERT SENT !!!")

        # In a real scenario, this would use urllib.request with basic auth:
        # req = urllib.request.Request("https://api.twilio.com/...", data=encoded_data)
        # req.add_header("Authorization", "Basic " + encoded_credentials)
        # urllib.request.urlopen(req)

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
