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

        # Publisher to stop the robot
        self.cmd_vel_pub = self.create_publisher(Twist, '/model/security_robot/cmd_vel', 10)

        self.get_logger().info('Action Controller Started. Waiting for commands...')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            action = command_data.get('action')
            threat_type = command_data.get('type')

            if not command_data.get('threat_detected'):
                return

            if action:
                self.execute_action(action, threat_type)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type):
        self.get_logger().info(f"!!! EXECUTING MITIGATION: {action} for {threat_type} !!!")

        # Stop the robot first
        stop_msg = Twist()
        self.cmd_vel_pub.publish(stop_msg)

        # Simulation Logic
        action_lower = action.lower()
        if "spray" in action_lower or "extinguish" in action_lower:
            self.get_logger().info("--> ACTIVATING HYDRO SPRAY (Simulated Particle Emitter ON)")
        elif "lock" in action_lower:
            self.get_logger().info("--> LOCKING DOORS (Simulated: Doors turning RED, Joints Fixed)")
        elif "cut power" in action_lower:
            self.get_logger().info("--> CUTTING POWER (Simulated: Smart Breaker OFF)")
        elif "close valve" in action_lower:
            self.get_logger().info("--> CLOSING GAS VALVE (Simulated: Valve Actuator CLOSED)")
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
