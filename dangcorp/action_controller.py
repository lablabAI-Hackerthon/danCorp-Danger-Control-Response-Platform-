import rclpy
from rclpy.node import Node
from std_msgs.msg import String
from geometry_msgs.msg import Twist
import json

class ActionController(Node):
    def __init__(self):
        super().__init__('action_controller')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.cmd_vel_publisher = self.create_publisher(Twist, '/model/security_robot/cmd_vel', 10)
        self.valid_actions = ['spray', 'lock', 'cut power', 'close valve']
        self.get_logger().info('Action Controller Started. Waiting for commands...')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)

            if not isinstance(command_data, dict):
                return

            action = command_data.get('action')
            threat_type = command_data.get('type')

            if action is not None and threat_type is not None and isinstance(action, str) and isinstance(threat_type, str):
                action_lower = action.lower()
                matched_action = next((valid for valid in self.valid_actions if valid in action_lower), None)
                if matched_action:
                    self.execute_action(matched_action, threat_type)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        self.get_logger().info(f"EXECUTING ACTION: {action} for threat: {threat_type}")

        # Stop robot movement
        twist_msg = Twist()
        twist_msg.linear.x = 0.0
        twist_msg.linear.y = 0.0
        twist_msg.linear.z = 0.0
        twist_msg.angular.x = 0.0
        twist_msg.angular.y = 0.0
        twist_msg.angular.z = 0.0
        self.cmd_vel_publisher.publish(twist_msg)

        # Simulation Logic Placeholders
        if action == "spray":
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif action == "lock":
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif action == "cut power":
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif action == "close valve":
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
