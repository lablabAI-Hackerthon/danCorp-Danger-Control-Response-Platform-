import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json

class ActionController(Node):
    VALID_ACTIONS = ['spray', 'lock', 'cut power', 'close valve']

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

    def halt_robot(self):
        halt_msg = Twist()
        self.cmd_vel_pub.publish(halt_msg)
        self.get_logger().info('Robot halted.')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)

            if not isinstance(command_data, dict):
                self.get_logger().error('Command payload is not a dictionary')
                return

            action = command_data.get('action')
            threat_type = command_data.get('type')

            if not isinstance(action, str) or not isinstance(threat_type, str):
                self.get_logger().error('Invalid command format: action and type must be strings')
                return

            action_lower = action.lower()
            if any(valid_act in action_lower for valid_act in self.VALID_ACTIONS):
                self.halt_robot()
                self.execute_action(action, threat_type)
            else:
                self.get_logger().warn(f"Unrecognized action: {action}")

        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        self.get_logger().info(f"EXECUTING ACTION: {action} for threat: {threat_type}")

        # Simulation Logic Placeholders
        action_lower = action.lower()
        if "spray" in action_lower:
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif "lock" in action_lower:
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif "cut power" in action_lower:
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif "close valve" in action_lower:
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
