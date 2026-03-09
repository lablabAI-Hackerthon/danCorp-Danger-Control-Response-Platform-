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
        self.cmd_vel_pub = self.create_publisher(Twist, '/model/security_robot/cmd_vel', 10)
        self.get_logger().info('Action Controller Started. Waiting for commands...')

        self.valid_actions = ["spray", "lock", "cut power", "close valve"]

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            action = command_data.get('action')
            threat_type = command_data.get('type')

            if action:
                self.execute_action(action, threat_type)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        action_lower = action.lower()

        # Check against allowlist
        if not any(valid_act in action_lower for valid_act in self.valid_actions):
            self.get_logger().warn(f"Action '{action}' is not in allowlist. Ignoring.")
            return

        self.get_logger().info(f"EXECUTING ACTION: {action} for threat: {threat_type}")

        # Halt the robot
        halt_msg = Twist()
        self.cmd_vel_pub.publish(halt_msg)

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
