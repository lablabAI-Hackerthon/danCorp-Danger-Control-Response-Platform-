import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json

def sanitize_log_input(text):
    if not isinstance(text, str):
        text = str(text)
    return text.replace('\n', ' ').replace('\r', ' ')

class ActionController(Node):
    def __init__(self):
        super().__init__('action_controller')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.cmd_vel_pub = self.create_publisher(Twist, '/model/security_robot/cmd_vel', 10)
        self.valid_actions = ['spray', 'lock', 'cut power', 'close valve']
        self.get_logger().info('Action Controller Started. Waiting for commands...')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            if not isinstance(command_data, dict):
                self.get_logger().error('Failed to decode command JSON: Not a dictionary')
                return

            action = command_data.get('action')
            threat_type = command_data.get('type')

            if action and isinstance(action, str) and threat_type and isinstance(threat_type, str):
                self.execute_action(action, threat_type)
            else:
                 self.get_logger().error('Failed to decode command JSON: Missing or invalid action/type')
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        action_lower = action.lower()
        if action_lower not in self.valid_actions:
            self.get_logger().error(f"Unvalidated Action Execution prevented: {sanitize_log_input(action)}")
            return

        self.get_logger().info(f"EXECUTING ACTION: {sanitize_log_input(action)} for threat: {sanitize_log_input(threat_type)}")

        # Stop robot movement
        stop_msg = Twist()
        self.cmd_vel_pub.publish(stop_msg)

        # Simulation Logic Placeholders
        if "spray" == action_lower:
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif "lock" == action_lower:
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif "cut power" == action_lower:
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif "close valve" == action_lower:
            self.get_logger().info("--> Gas Valve Actuator: CLOSED")
        else:
            self.get_logger().info(f"--> Generic Action Triggered: {sanitize_log_input(action)}")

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
