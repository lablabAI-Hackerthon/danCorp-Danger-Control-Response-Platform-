import rclpy
from rclpy.node import Node
import py_trees
import time
import random
from std_msgs.msg import Bool

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)

    def update(self):
        # Simulate a sensor check (random probability)
        if random.random() < 0.05: # 5% chance of anomaly for testing
            py_trees.blackboard.Blackboard.set("sensor_trigger", True)

        trigger = py_trees.blackboard.Blackboard.get("sensor_trigger")
        if trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE


class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def initialise(self):
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        py_trees.blackboard.Blackboard.set("result_received", False)
        self.node.get_logger().info("ConsultGemini: Trigger sent.")

    def update(self):
        # In a complete implementation, this would subscribe to a result topic.
        # For simplicity, we assume the action controller handles the output directly,
        # and we just return SUCCESS after triggering.
        return py_trees.common.Status.SUCCESS


class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("ExecuteContainment: Executing containment protocol.")
        py_trees.blackboard.Blackboard.set("sensor_trigger", False)
        return py_trees.common.Status.SUCCESS


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')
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

        # Check for anomalies
        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # Execute Containment
        execute_containment = ExecuteContainment(name="Execute_Containment", node=self)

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
        # In a real application we would visualize or log the tree status
        # print(py_trees.display.ascii_tree(self.root))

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
