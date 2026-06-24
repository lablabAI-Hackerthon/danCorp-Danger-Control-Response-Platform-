import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import json

class ActionController(Node):
    def __init__(self):
        super().__init__('action_controller')
        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.get_logger().info('Action Controller Started. Waiting for commands...')

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            if not isinstance(command_data, dict):
                self.get_logger().error('Parsed command is not a dictionary')
                return

            action = command_data.get('action')
            threat_type = command_data.get('type')

            if action:
                self.execute_action(action, threat_type)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')
        except AttributeError:
            self.get_logger().error('AttributeError during JSON processing')

    def execute_action(self, action, threat_type):
        self.get_logger().info(f"EXECUTING ACTION: {action} for threat: {threat_type}")

        # Simulation Logic Placeholders
        if "spray" in action.lower():
            self.get_logger().info("--> Activating Hydro Spray (Particle Emitter ON)")
        elif "lock" in action.lower():
            self.get_logger().info("--> Locking all doors (Joint Velocity = 0, Color = RED)")
        elif "cut power" in action.lower():
            self.get_logger().info("--> Smart Breaker Triggered: Power OFF")
        elif "close valve" in action.lower():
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
