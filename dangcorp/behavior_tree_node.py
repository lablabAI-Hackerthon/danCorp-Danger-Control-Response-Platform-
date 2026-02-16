import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Empty
import py_trees
import json
import time

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        # Check if anomaly flag is set in blackboard
        if self.blackboard.exists("anomaly_triggered") and self.blackboard.anomaly_triggered:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="ConsultGemini"):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def initialise(self):
        # Reset result flag
        self.blackboard.result_received = False
        self.blackboard.threat_detected = False

        # Trigger Gemini
        msg = Empty()
        self.node.trigger_pub.publish(msg)
        self.node.get_logger().info("ConsultGemini: Triggered Gemini. Waiting for response...")

    def update(self):
        if self.blackboard.exists("result_received") and self.blackboard.result_received:
            if self.blackboard.threat_detected:
                self.node.get_logger().warn(f"ConsultGemini: Threat Confirmed! Type: {self.blackboard.threat_type}")
                return py_trees.common.Status.SUCCESS
            else:
                self.node.get_logger().info("ConsultGemini: No threat detected. False positive.")
                # Clear anomaly so we return to patrol
                self.blackboard.anomaly_triggered = False
                return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="ExecuteContainment"):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        action = self.blackboard.threat_action
        self.node.get_logger().warn(f"ExecuteContainment: Executing containment action: {action}")
        # In a real system, we would trigger the action controller here or verify it executed.
        # Since the Reasoning Agent already published to /robot/command, the Action Controller should have picked it up.

        # Clear the anomaly state as we have handled it
        self.blackboard.anomaly_triggered = False
        return py_trees.common.Status.SUCCESS

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="Patrol"):
        super().__init__(name)
        self.node = node

    def update(self):
        # self.node.get_logger().info("Patrol: Patrolling...", throttle_duration_sec=5)
        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree Node...')

        # Publishers
        self.trigger_pub = self.create_publisher(Empty, '/gemini/trigger', 10)

        # Subscribers
        self.create_subscription(Empty, '/anomaly/trigger', self.anomaly_callback, 10)
        self.create_subscription(String, '/robot/command', self.command_callback, 10)

        # Blackboard
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.anomaly_triggered = False
        self.blackboard.result_received = False

        # Tree Setup
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        self.behaviour_tree.setup(timeout=15)

        self.timer = self.create_timer(0.5, self.tick) # Tick every 0.5 seconds
        self.get_logger().info('Behavior Tree Initialized. Waiting for anomalies...')

    def anomaly_callback(self, msg):
        self.get_logger().warn("Anomaly Sensor Triggered!")
        self.blackboard.anomaly_triggered = True

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.threat_type = data.get('type', 'Unknown')
            self.blackboard.threat_action = data.get('action', 'None')
            self.blackboard.result_received = True
            self.get_logger().info(f"Received Gemini Result: Threat={self.blackboard.threat_detected}")
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode JSON from /robot/command")

    def create_behavior_tree(self):
        # Root Selector: Prioritize Emergency over Patrol
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly(name="Check Anomaly")
        consult_gemini = ConsultGemini(self, name="Consult Gemini")
        execute_containment = ExecuteContainment(self, name="Execute Containment")

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol = Patrol(self, name="Patrol Waypoints")
        patrol_seq.add_children([patrol])

        root.add_children([emergency_seq, patrol_seq])

        return root

    def tick(self):
        self.behaviour_tree.tick()

def main(args=None):
    rclpy.init(args=args)
    node = BehaviorTreeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
