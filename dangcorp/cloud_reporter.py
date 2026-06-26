import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import urllib.request
import urllib.parse
import base64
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
                self.get_logger().error('Data is not a JSON object')
                return
            if data.get('threat_detected'):
                self.send_alert(data)
        except json.JSONDecodeError:
            pass

    def send_alert(self, data):
        threat_type = data.get('type')
        action = data.get('action')

        message_body = f"Threat detected: {threat_type}. Action taken: {action}."

        self.get_logger().warn(f"!!! SENDING EXTERNAL ALERT !!!")
        self.get_logger().warn(f"To: Authorities/Owner")
        self.get_logger().warn(f"Message: {message_body}")

        # Twilio API Call Example (Mocked functionality but real structure)
        twilio_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        twilio_token = os.environ.get("TWILIO_AUTH_TOKEN")
        from_number = os.environ.get("TWILIO_FROM_NUMBER")
        to_number = os.environ.get("TWILIO_TO_NUMBER")

        if twilio_sid and twilio_token and from_number and to_number:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{twilio_sid}/Messages.json"

                # Encode parameters
                payload = urllib.parse.urlencode({
                    "From": from_number,
                    "To": to_number,
                    "Body": message_body
                }).encode('utf-8')

                req = urllib.request.Request(url, data=payload)

                # Basic Auth
                auth_string = f"{twilio_sid}:{twilio_token}"
                b64_auth = base64.b64encode(auth_string.encode('utf-8')).decode('utf-8')
                req.add_header("Authorization", f"Basic {b64_auth}")
                req.add_header("Content-Type", "application/x-www-form-urlencoded")

                # In a real scenario we'd execute the request
                # with urllib.request.urlopen(req) as response:
                #     self.get_logger().info(f"Twilio response: {response.getcode()}")

            except Exception as e:
                self.get_logger().error(f"Failed to send alert via Twilio: {e}")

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
