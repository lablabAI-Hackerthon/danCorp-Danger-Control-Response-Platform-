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
            self.get_logger().info(f"Received Command: {command_data}")

            action = command_data.get('action')
            threat_type = command_data.get('type')

            # Additional check for 'threat_detected' bool
            if command_data.get('threat_detected', False):
                if action:
                    self.execute_action(action, threat_type)
                else:
                    self.get_logger().warn("Threat detected but no action specified.")
            else:
                self.get_logger().info("No threat detected. No action taken.")

        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')
        except Exception as e:
            self.get_logger().error(f'Error executing command: {e}')

    def execute_action(self, action, threat_type):
        self.get_logger().info(f"*** EXECUTING CONTAINMENT ACTION: {action.upper()} ***")
        self.get_logger().info(f"*** THREAT TYPE: {threat_type.upper()} ***")

        action_lower = action.lower()

        # Simulation Logic Placeholders with more detailed logs
        if "spray" in action_lower or "water" in action_lower:
            self.get_logger().info("--> ACTUATOR: Hydro Spray Pump [ON]")
            self.get_logger().info("--> VISUAL: Spawning Water Particles")

        elif "lock" in action_lower or "door" in action_lower:
            self.get_logger().info("--> ACTUATOR: Door Locks [ENGAGED]")
            self.get_logger().info("--> VISUAL: Door LEDs turn RED")

        elif "cut power" in action_lower or "breaker" in action_lower:
            self.get_logger().info("--> ACTUATOR: Smart Breaker [TRIPPED]")
            self.get_logger().info("--> VISUAL: Lights OFF")

        elif "valve" in action_lower or "gas" in action_lower:
            self.get_logger().info("--> ACTUATOR: Main Gas Valve [CLOSED]")
            self.get_logger().info("--> VISUAL: Gas Meter Indicator GREEN")

        else:
            self.get_logger().info(f"--> ACTUATOR: Generic Action Triggered: {action}")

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
