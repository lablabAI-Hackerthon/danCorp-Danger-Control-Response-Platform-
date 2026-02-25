import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json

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
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode alert JSON')

    def send_alert(self, data):
        threat_type = data.get('type', 'Unknown')
        action = data.get('action', 'Unknown')
        confidence = data.get('confidence', 0.0)

        # Mock Twilio/API call
        self.get_logger().warn(f"!!! ALERTING EXTERNAL AUTHORITIES !!!")
        self.get_logger().warn(f"RECIPIENT: 911 / Fire Dept / Owner")
        self.get_logger().warn(f"MESSAGE: Threat CONFIRMED: {threat_type} (Confidence: {confidence:.2f}). Robot Action: {action}.")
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
