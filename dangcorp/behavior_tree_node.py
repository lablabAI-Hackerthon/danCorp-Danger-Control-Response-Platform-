import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
import py_trees
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)

    def setup(self, **kwargs):
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        # Simulate sensor triggering with random probability
        if random.random() < 0.05:  # 5% chance to trigger
            self.blackboard.sensor_trigger = True

        if self.blackboard.exists("sensor_trigger") and self.blackboard.sensor_trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, publisher):
        super(ConsultGemini, self).__init__(name)
        self.publisher = publisher
        self.blackboard = py_trees.blackboard.Blackboard()

    def initialise(self):
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.blackboard.result_received = False

    def update(self):
        # For simplicity in this mock simulation, we just return SUCCESS
        # In a real scenario, we might wait until result_received is True
        return py_trees.common.Status.SUCCESS

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        # Reset trigger unconditionally to prevent infinite loop
        self.blackboard.sensor_trigger = False
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.gemini_trigger_pub = self.create_publisher(
            Bool,
            '/consult_gemini_trigger',
            10)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="CheckAnomaly")

        consult_gemini = ConsultGemini(name="ConsultGemini", publisher=self.gemini_trigger_pub)

        execute_containment = ExecuteContainment(name="ExecuteContainment")

        emergency_seq.add_children([anomaly_detected, consult_gemini, execute_containment])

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
