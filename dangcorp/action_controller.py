import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json

def sanitize_log_input(text):
    return str(text).replace('\n', ' ').replace('\r', ' ')

class ActionController(Node):
    ALLOWED_ACTIONS = ['spray', 'lock', 'cut power', 'close valve']

    def __init__(self):
        super().__init__('action_controller')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.cmd_vel_pub = self.create_publisher(Twist, '/model/security_robot/cmd_vel', 10)
        self.get_logger().info('Action Controller Started. Waiting for commands...')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            action = command_data.get('action')
            threat_type = command_data.get('type')

            if action is not None:
                if not isinstance(action, str):
                    self.get_logger().error(sanitize_log_input(f'Invalid action type: {type(action)}'))
                    return
                if action.lower() not in [a.lower() for a in self.ALLOWED_ACTIONS]:
                    self.get_logger().error(sanitize_log_input(f'Unauthorized action requested: {action}'))
                    return
                self.execute_action(action, threat_type)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        action_lower = action.lower()
        self.get_logger().info(f"EXECUTING ACTION: {action} for threat: {threat_type}")

        # Simulation Logic Placeholders
        if "spray" in action_lower:
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif "lock" in action_lower:
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif "cut power" in action_lower:
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif "close valve" in action_lower:
            self.get_logger().info("--> Gas Valve Actuator: CLOSED")
        else:
            self.get_logger().info(f"--> Generic Action Triggered: {action}")

        twist = Twist()
        self.cmd_vel_pub.publish(twist)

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
