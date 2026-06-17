import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ConsultGeminiClient")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.publisher_ = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.timeout = 10.0
        self.start_time = None

    def setup(self, **kwargs):
        pass

    def initialise(self):
        self.node.get_logger().info("Consulting Gemini (triggering)...")
        msg = Bool()
        msg.data = True
        self.publisher_.publish(msg)
        self.start_time = self.node.get_clock().now()
        self.blackboard.set("result_received", False)

    def update(self):
        if self.blackboard.get("result_received"):
            self.node.get_logger().info("Gemini response received.")
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        elapsed_time = (self.node.get_clock().now() - self.start_time).nanoseconds / 1e9
        if elapsed_time > self.timeout:
            self.node.get_logger().warn("Gemini consultation timed out.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        pass

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard setup
        self.blackboard = py_trees.blackboard.Client(name="BTNodeClient")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.set("result_received", False)

        # Subscribers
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
            # If we get a valid command, we assume Gemini has responded
            self.blackboard.set("result_received", True)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected") # Placeholder

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # Execute Containment (Mock action)
        execute_containment = py_trees.behaviours.Success(name="Execute_Containment") # Placeholder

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
