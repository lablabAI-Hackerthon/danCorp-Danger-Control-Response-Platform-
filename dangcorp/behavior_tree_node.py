import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import py_trees
import time
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(CheckAnomaly, self).__init__(name)
        self.node = node

    def update(self):
        # Simulate a sensor reading via random probability check
        if random.random() < 0.05:  # 5% chance of anomaly per tick
            self.node.get_logger().info("CheckAnomaly: Anomaly detected by sensors!")
            self.blackboard.set("sensor_trigger", True)
            return py_trees.common.Status.SUCCESS
        else:
            self.blackboard.set("sensor_trigger", False)
            return py_trees.common.Status.FAILURE

    def setup(self, **kwargs):
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.timeout = 10.0
        self.start_time = None

    def setup(self, **kwargs):
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

    def initialise(self):
        self.node.get_logger().info("ConsultGemini: Sending trigger to Reasoning Agent...")
        msg = Bool()
        msg.data = True
        self.node.trigger_publisher.publish(msg)
        self.blackboard.set("result_received", False)
        self.start_time = time.time()

    def update(self):
        if self.blackboard.exists("result_received") and self.blackboard.get("result_received"):
            self.node.get_logger().info("ConsultGemini: Response received.")
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > self.timeout:
            self.node.get_logger().warn("ConsultGemini: Timed out waiting for response.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.trigger_publisher = self.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.command_subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.get_logger().info('Initializing Behavior Tree...')
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        # When reasoning agent publishes a decision, update the blackboard
        blackboard = py_trees.blackboard.Client(name="BTNode")
        blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        blackboard.set("result_received", True)

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="Anomaly Detected?", node=self)
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        emergency_seq.add_children([anomaly_detected, consult_gemini])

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
