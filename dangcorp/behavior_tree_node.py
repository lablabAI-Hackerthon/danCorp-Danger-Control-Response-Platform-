import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import time
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = self.attach_blackboard_client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="threat_detected", access=py_trees.common.Access.WRITE)
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.start_time = None

    def initialise(self):
        self.node.get_logger().info("ConsultGemini: Initialising...")
        # Send trigger to Reasoning Agent
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.start_time = time.time()
        if self.blackboard.exists("result_received"):
            self.blackboard.unset("result_received")

    def update(self):
        # Timeout check
        if time.time() - self.start_time > 10.0:
            self.node.get_logger().warn("ConsultGemini: Timeout waiting for response.")
            return py_trees.common.Status.FAILURE

        # Check blackboard for result
        if self.blackboard.exists("result_received"):
            self.node.get_logger().info("ConsultGemini: Result received.")
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("Executing containment...")
        return py_trees.common.Status.SUCCESS

class ThreatConfirmed(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ThreatConfirmed, self).__init__(name)
        self.node = node
        self.blackboard = self.attach_blackboard_client(name=self.name)
        self.blackboard.register_key(key="threat_detected", access=py_trees.common.Access.READ)

    def update(self):
        if self.blackboard.exists("threat_detected") and self.blackboard.threat_detected:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.blackboard = py_trees.blackboard.Client(name="BTNode")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="threat_detected", access=py_trees.common.Access.WRITE)

        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.result_received = True
            self.get_logger().info(f"Received result: Threat detected = {self.blackboard.threat_detected}")
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode command JSON")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        # To simulate triggering, we'll just let it succeed here in tests
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected") # Placeholder

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        threat_confirmed = ThreatConfirmed(name="Threat Confirmed?", node=self)
        execute_containment = ExecuteContainment(name="execute_containment", node=self)

        emergency_seq.add_children([anomaly_detected, consult_gemini, threat_confirmed, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = py_trees.behaviours.Running(name="Patrol Waypoints") # Placeholder
        patrol_seq.add_children([patrol_action])

        # Idle
        idle = py_trees.behaviours.Success(name="Idle")

        root.add_children([emergency_seq, patrol_seq, idle])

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
