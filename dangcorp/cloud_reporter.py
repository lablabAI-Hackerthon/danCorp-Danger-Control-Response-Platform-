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
            else:
                 self.get_logger().debug("No threat to report.")
        except json.JSONDecodeError:
            self.get_logger().error("Cloud Reporter: JSON Decode Error")

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')
        confidence = data.get('confidence', 'N/A')

        # Mock Twilio/API call
        self.get_logger().warn(f"==========================================")
        self.get_logger().warn(f"!!! EXTERNAL API ALERT TRIGGERED !!!")
        self.get_logger().warn(f"TO: Emergency Services / Homeowner")
        self.get_logger().warn(f"SUBJECT: {threat_type.upper()} DETECTED")
        self.get_logger().warn(f"BODY: A {threat_type} has been detected with {confidence} confidence.")
        self.get_logger().warn(f"ACTION TAKEN: {action}")
        self.get_logger().warn(f"==========================================")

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
