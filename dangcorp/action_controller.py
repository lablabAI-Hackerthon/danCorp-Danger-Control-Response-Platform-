import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json

def sanitize_log_input(text):
    if not isinstance(text, str):
        return str(text)
    return text.replace('\n', ' ').replace('\r', ' ')

class ActionController(Node):
    def __init__(self):
        super().__init__('action_controller')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.cmd_vel_publisher = self.create_publisher(
            Twist,
            '/model/security_robot/cmd_vel',
            10)
        self.valid_actions = {'spray', 'lock', 'cut power', 'close valve'}
        self.get_logger().info('Action Controller Started. Waiting for commands...')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            if not isinstance(command_data, dict):
                self.get_logger().error('Command payload must be a JSON object')
                return

            action = command_data.get('action')
            threat_type = command_data.get('type')

            if isinstance(action, str) and isinstance(threat_type, str):
                if action.lower() in self.valid_actions:
                    self.execute_action(action, threat_type)
                else:
                    self.get_logger().warn(f"Invalid action requested: {sanitize_log_input(action)}")
            else:
                self.get_logger().error('Command action and type must be strings')

        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        safe_action = sanitize_log_input(action)
        safe_type = sanitize_log_input(threat_type)
        self.get_logger().info(f"EXECUTING ACTION: {safe_action} for threat: {safe_type}")

        # Halt the robot
        stop_msg = Twist()
        self.cmd_vel_publisher.publish(stop_msg)

        # Simulation Logic Placeholders
        if "spray" in safe_action.lower():
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif "lock" in safe_action.lower():
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif "cut power" in safe_action.lower():
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif "close valve" in safe_action.lower():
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
