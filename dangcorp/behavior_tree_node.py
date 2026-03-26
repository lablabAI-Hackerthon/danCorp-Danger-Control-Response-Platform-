import rclpy
from rclpy.node import Node
import py_trees
import time
import random
from std_msgs.msg import Bool, String

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super().__init__(name)

    def update(self):
        # Simulate sensor triggering anomaly
        if random.random() < 0.05:  # 5% chance every tick
            self.blackboard = py_trees.blackboard.Client(name=self.name)
            self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
            self.blackboard.sensor_trigger = True

        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

        if hasattr(self.blackboard, 'sensor_trigger') and self.blackboard.sensor_trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def initialise(self):
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.result_received = False
        self.start_time = time.time()

        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.node.get_logger().info("ConsultGemini: Trigger sent.")

    def update(self):
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)

        if hasattr(self.blackboard, 'result_received') and self.blackboard.result_received:
            self.node.get_logger().info("ConsultGemini: Result received.")
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > 10.0:
            self.node.get_logger().warn("ConsultGemini: Timeout waiting for result.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node

    def update(self):
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.sensor_trigger = False
        self.node.get_logger().info("ExecuteContainment: Threat containment complete, resetting trigger.")
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')
        self.root = self.create_behavior_tree()

        self.command_sub = self.create_subscription(String, '/robot/command', self.command_callback, 10)
        self.blackboard = py_trees.blackboard.Client(name="node_client")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        self.get_logger().info(f"Behavior Tree: Received command on /robot/command")
        self.blackboard.result_received = True

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)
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
