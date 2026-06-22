import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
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
                self.get_logger().error('Alert JSON is not a dictionary')
                return

            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        # Mock Twilio/API call
        message = f"Threat detected: {threat_type}. Action taken: {action}."
        encoded_message = urllib.parse.quote(message)

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message}")
        self.get_logger().warn(f"Encoded: {encoded_message}")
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
