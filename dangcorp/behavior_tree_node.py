import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import String, Empty
import json
import time

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()
        self.result_received = False

    def setup(self, **kwargs):
        self.publisher = self.node.create_publisher(Empty, '/gemini/trigger', 10)
        self.subscription = self.node.create_subscription(String, '/robot/command', self.command_callback, 10)

    def initialise(self):
        self.result_received = False
        self.node.get_logger().info(f"[{self.name}] Triggering Gemini...")
        msg = Empty()
        self.publisher.publish(msg)

    def update(self):
        if self.result_received:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.RUNNING

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.threat_type = data.get('type', 'Unknown')
            self.blackboard.action = data.get('action', 'None')
            self.result_received = True
            self.node.get_logger().info(f"[{self.name}] Gemini Result: {data}")
        except json.JSONDecodeError:
            self.node.get_logger().error(f"[{self.name}] Failed to decode JSON from /robot/command")

    def terminate(self, new_status):
        pass

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        # We check if threat_detected exists. If not, it's safer to fail or assume no threat.
        if hasattr(self.blackboard, 'threat_detected') and self.blackboard.threat_detected:
            self.node.get_logger().info(f"[{self.name}] Threat Confirmed: {self.blackboard.threat_type}. Containment Action '{self.blackboard.action}' executed via /robot/command.")
            return py_trees.common.Status.SUCCESS
        else:
            self.node.get_logger().info(f"[{self.name}] No threat to contain.")
            return py_trees.common.Status.FAILURE

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(CheckAnomaly, self).__init__(name)
        self.node = node
        self.triggered = False

    def setup(self, **kwargs):
        self.sub = self.node.create_subscription(Empty, '/simulation/trigger_anomaly', self.callback, 10)

    def callback(self, msg):
        self.triggered = True
        self.node.get_logger().info("ANOMALY TRIGGERED VIA TOPIC!")

    def update(self):
        if self.triggered:
            self.triggered = False # Reset immediately so next tick fails (unless memory catches it)
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(Patrol, self).__init__(name)
        self.node = node

    def update(self):
        # self.node.get_logger().info("Patrolling...")
        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Initialize Blackboard
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.threat_detected = False

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def create_behavior_tree(self):
        # Anomaly Detection
        check_anomaly = CheckAnomaly("AnomalyDetected?", self)

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # Execute Containment
        execute_containment = ExecuteContainment(name="Execute_Containment", node=self)

        # Emergency Sequence (Memory=True is crucial)
        emergency_flow = py_trees.composites.Sequence(name="Emergency Flow", memory=True)
        emergency_flow.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = Patrol(name="Patrol Waypoints", node=self)
        patrol_seq.add_children([patrol_action])

        # Idle
        idle = py_trees.behaviours.Success(name="Idle")

        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)
        root.add_children([emergency_flow, patrol_seq, idle])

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
