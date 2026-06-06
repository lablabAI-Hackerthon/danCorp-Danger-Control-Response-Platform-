import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.blackboard = py_trees.blackboard.Blackboard()
        self.start_time = None
        self.timeout = 10.0

    def initialise(self):
        self.node.get_logger().info("ConsultGemini: Initializing, publishing trigger...")
        self.publisher.publish(Bool(data=True))
        self.blackboard.set("result_received", None)
        self.start_time = self.node.get_clock().now()

    def update(self):
        result = self.blackboard.get("result_received")
        if result is not None:
            self.node.get_logger().info(f"ConsultGemini: Result received - {result}")
            return py_trees.common.Status.SUCCESS

        current_time = self.node.get_clock().now()
        elapsed_time = (current_time.nanoseconds - self.start_time.nanoseconds) / 1e9

        if elapsed_time > self.timeout:
            self.node.get_logger().warn("ConsultGemini: Timeout waiting for result.")
            return py_trees.common.Status.FAILURE

        self.node.get_logger().info("ConsultGemini: Waiting for result...")
        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.blackboard = py_trees.blackboard.Blackboard()

        self.command_subscription = self.create_subscription(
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
            self.blackboard.set("result_received", data)
            self.get_logger().info("Behavior Tree: Received result from Reasoning Agent.")
        except json.JSONDecodeError:
            self.get_logger().error("Behavior Tree: Failed to decode command JSON")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini (Custom action)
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
