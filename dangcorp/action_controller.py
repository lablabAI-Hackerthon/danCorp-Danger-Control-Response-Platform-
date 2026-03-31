import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json

def sanitize_log_input(text):
    if text is None:
        return ""
    return str(text).replace('\n', ' ').replace('\r', ' ')

class ActionController(Node):
    def __init__(self):
        super().__init__('action_controller')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.cmd_vel_pub = self.create_publisher(
            Twist,
            '/model/security_robot/cmd_vel',
            10)
        self.get_logger().info('Action Controller Started. Waiting for commands...')

        self.allowed_actions = ['spray', 'lock', 'cut power', 'close valve']

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            if not isinstance(command_data, dict):
                self.get_logger().error('Invalid command format: payload must be a JSON dictionary')
                return

            action = command_data.get('action')
            threat_type = command_data.get('type')

            if not isinstance(action, str) or not isinstance(threat_type, str):
                self.get_logger().error('Invalid command format: action and type must be strings')
                return

            action = action.lower()
            if action in self.allowed_actions:
                self.execute_action(action, threat_type)
            else:
                self.get_logger().warn(f"Action '{sanitize_log_input(action)}' is not in the allowlist. Ignoring.")
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        action_clean = sanitize_log_input(action)
        threat_type_clean = sanitize_log_input(threat_type)
        self.get_logger().info(f"EXECUTING ACTION: {action_clean} for threat: {threat_type_clean}")

        # Halt the robot
        stop_msg = Twist()
        self.cmd_vel_pub.publish(stop_msg)

        if "spray" in action_clean:
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif "lock" in action_clean:
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif "cut power" in action_clean:
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif "close valve" in action_clean:
            self.get_logger().info("--> Gas Valve Actuator: CLOSED")

def main(args=None):
    rclpy.init(args=args)
    node = ActionController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
