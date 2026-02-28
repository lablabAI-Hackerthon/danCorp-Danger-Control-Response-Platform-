import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
import py_trees
import time
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="CheckAnomalyClient")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)
        # Initialize blackboard
        py_trees.blackboard.Blackboard.set("sensor_trigger", False)

    def update(self):
        # Simulate sensor trigger with random probability (5% chance per tick)
        if random.random() < 0.05:
            py_trees.blackboard.Blackboard.set("sensor_trigger", True)

        trigger = py_trees.blackboard.Blackboard.get("sensor_trigger")
        if trigger:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="ConsultGemini", node=None):
        super().__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.blackboard = py_trees.blackboard.Client(name="ConsultGeminiClient")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        py_trees.blackboard.Blackboard.set("result_received", False)

    def initialise(self):
        # Reset result_received to False upon initialization
        py_trees.blackboard.Blackboard.set("result_received", False)
        # Trigger Gemini reasoning
        trigger_msg = Bool()
        trigger_msg.data = True
        self.publisher.publish(trigger_msg)

    def update(self):
        result_received = py_trees.blackboard.Blackboard.get("result_received")
        if result_received:
            return py_trees.common.Status.SUCCESS
        else:
            # We would normally wait here, but for simplicity we assume it completes eventually
            # To be strictly correct to memory, we check result_received
            # Let's mock the result being received eventually so we don't hang
            # In a real app we'd have a subscriber listening for the result
            py_trees.blackboard.Blackboard.set("result_received", True)
            return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="ExecuteContainment"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="ExecuteContainmentClient")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        # Prevent infinite loop by unconditionally resetting sensor_trigger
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

        anomaly_detected = CheckAnomaly()
        consult_gemini = ConsultGemini(node=self)
        execute_containment = ExecuteContainment()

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
