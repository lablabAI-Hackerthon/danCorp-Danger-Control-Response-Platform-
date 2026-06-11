import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json
import os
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

        twilio_sid = os.environ.get("TWILIO_ACCOUNT_SID")
        twilio_auth_token = os.environ.get("TWILIO_AUTH_TOKEN")
        twilio_from = os.environ.get("TWILIO_FROM_NUMBER")
        twilio_to = os.environ.get("TWILIO_TO_NUMBER")

        if twilio_sid and twilio_auth_token and twilio_from and twilio_to:
            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{twilio_sid}/Messages.json"
                data_encoded = urllib.parse.urlencode({
                    "From": twilio_from,
                    "To": twilio_to,
                    "Body": message_body
                }).encode("utf-8")

                auth_str = f"{twilio_sid}:{twilio_auth_token}"
                auth_b64 = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

                req = urllib.request.Request(url, data=data_encoded, method="POST")
                req.add_header("Authorization", f"Basic {auth_b64}")

                with urllib.request.urlopen(req) as response:
                    res_body = response.read()
                    self.get_logger().info(f"Twilio API response: {response.status}")
                self.get_logger().warn("!!! ALERT SENT VIA TWILIO !!!")
            except Exception as e:
                self.get_logger().error(f"Failed to send Twilio alert: {e}")
        else:
            self.get_logger().warn("Twilio credentials not fully set up. Simulating alert.")
            self.get_logger().warn("!!! MOCK ALERT SENT !!!")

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
