import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

# Blackboard to share data
class Blackboard:
    anomaly_detected = False
    action_taken = None

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="Check Anomaly"):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = Blackboard()

    def update(self):
        if self.blackboard.anomaly_detected:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="Consult Gemini"):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.trigger_pub = self.node.create_publisher(Bool, '/gemini/trigger', 10)

    def update(self):
        self.node.get_logger().info("[BT] Triggering Gemini...")
        msg = Bool()
        msg.data = True
        self.trigger_pub.publish(msg)
        # In a real sync node we might wait, but here we just trigger and succeed to move to containment
        return py_trees.common.Status.SUCCESS

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="Execute Containment"):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("[BT] Containment Phase: Monitoring actions...")
        # Ideally this would verify the action completion
        return py_trees.common.Status.SUCCESS

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="Patrol"):
        super(Patrol, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("[BT] Patrolling...")
        return py_trees.common.Status.RUNNING

class Idle(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="Idle"):
        super(Idle, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("[BT] Idle.")
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.blackboard = Blackboard()

        # Subscriber for anomaly simulation
        self.create_subscription(Bool, '/anomaly_detected', self.anomaly_callback, 10)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        self.behaviour_tree.setup(timeout=15)

        self.timer = self.create_timer(1.0, self.tick)

    def anomaly_callback(self, msg):
        self.blackboard.anomaly_detected = msg.data
        if msg.data:
            self.get_logger().warn("Anomaly Detected via Sensor!")

    def create_behavior_tree(self):
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly(name="Anomaly Detected?")
        check_anomaly.blackboard = self.blackboard

        consult_gemini = ConsultGemini(self, name="Consult_Gemini")
        execute_containment = ExecuteContainment(self, name="Execute_Containment")

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol = Patrol(self, name="Patrol")
        patrol_seq.add_children([patrol])

        # Idle
        idle = Idle(self, name="Idle")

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
