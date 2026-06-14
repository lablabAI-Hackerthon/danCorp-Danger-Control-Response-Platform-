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
                self.get_logger().error('Failed to decode command JSON: Not a dictionary')
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def send_alert(self, data):
        import urllib.request
        import base64

        threat_type = data.get('type')
        action = data.get('action')

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")

        # Mock Twilio/API call using urllib.request
        try:
            url = "https://api.twilio.com/2010-04-01/Accounts/AC_MOCK/Messages.json"
            request = urllib.request.Request(url, method="POST")

            # Basic auth
            auth_string = 'AC_MOCK:MOCK_TOKEN'
            base64string = base64.b64encode(auth_string.encode('utf-8')).decode('utf-8')
            request.add_header("Authorization", f"Basic {base64string}")

            # Form data mock
            body = urllib.parse.urlencode({
                'To': '+1234567890',
                'From': '+0987654321',
                'Body': f'Threat detected: {threat_type}. Action taken: {action}.'
            }).encode('utf-8')

            # In real system, this would execute:
            # response = urllib.request.urlopen(request, data=body)
            # self.get_logger().info(f"Alert sent successfully, status {response.status}")

            self.get_logger().warn(f"To: Authorities/Owner")
            self.get_logger().warn(f"Message: Threat detected: {threat_type}. Action taken: {action}.")
            self.get_logger().warn(f"!!! ALERT SENT !!!")
        except Exception as e:
            self.get_logger().error(f"Failed to send alert: {e}")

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
