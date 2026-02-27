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

    def command_callback(self, msg):
        try:
            command_data = json.loads(msg.data)
            action = command_data.get('action')
            threat_type = command_data.get('type')
            confidence = command_data.get('confidence', 0.0)
            threat_detected = command_data.get('threat_detected', False)

            if threat_detected:
                self.execute_action(action, threat_type, confidence)
            else:
                self.get_logger().info("Analysis Complete: No threat detected. Continuing patrol.")

        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def execute_action(self, action, threat_type, confidence):
        self.get_logger().warn(f"!!! EXECUTING CONTAINMENT ACTION !!!")
        self.get_logger().warn(f"Threat: {threat_type} (Confidence: {confidence})")
        self.get_logger().warn(f"Action: {action}")

        # Stop the robot first
        stop_msg = Twist()
        self.cmd_vel_pub.publish(stop_msg)

        # Simulation Logic
        # In a full simulation, we would publish to specific topic to trigger plugins.
        # Here we simulate the effect via logs and hypothetical topic publications.

        action_lower = action.lower() if action else ""

        if "spray" in action_lower or "water" in action_lower:
            self.get_logger().info("--> ACTUATOR: Hydro Spray Activated (Particle Emitter ON)")
            # Trigger Fire Extinguisher Plugin

        elif "lock" in action_lower:
            self.get_logger().info("--> ACTUATOR: Smart Locks Engaged (Doors: LOCKED, Color: RED)")
            # Trigger Visual Change Plugin

        elif "cut power" in action_lower or "power" in action_lower:
            self.get_logger().info("--> ACTUATOR: Smart Breaker Triggered (Power: OFF)")
            # Trigger Light Dimming Plugin

        elif "close valve" in action_lower or "valve" in action_lower:
            self.get_logger().info("--> ACTUATOR: Gas Valve Servo Rotated (Valve: CLOSED)")
            # Trigger Gas Flow Stop Plugin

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
