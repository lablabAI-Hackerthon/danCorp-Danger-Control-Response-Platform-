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
            pass

    def send_alert(self, data):
        # Redact sensitive info for logging
        threat_type = '[REDACTED]'
        action = '[REDACTED]'
        recipient = '[REDACTED]'

        # Determine actual recipient based on data (unredacted usage)
        actual_threat = data.get('type', '')
        actual_action = data.get('action', '')

        if 'fire' in actual_threat.lower():
            actual_recipient = 'Fire Dept'
        elif 'intruder' in actual_threat.lower() or 'weapon' in actual_threat.lower():
            actual_recipient = 'Police'
        else:
            actual_recipient = 'Owner'

        # Log Redacted Alert
        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: {recipient}")
        self.get_logger().warn(f"Message: Threat detected: {threat_type}. Action taken: {action}.")
        self.get_logger().warn(f"!!! ALERT SENT !!!")

        # In a real implementation, we would call Twilio/SendGrid here using the unredacted data.
        # print(f"[MOCK API CALL] Sending to {actual_recipient}: {actual_threat} detected. {actual_action} initiated.")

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
