import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import py_trees

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)

        self.trigger_pub = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def initialise(self):
        self.blackboard.result_received = False
        msg = Bool()
        msg.data = True
        self.trigger_pub.publish(msg)
        self.start_time = self.node.get_clock().now()
        self.node.get_logger().info("ConsultGemini: Published trigger, waiting for response...")

    def update(self):
        if self.blackboard.result_received:
            self.node.get_logger().info("ConsultGemini: Received response.")
            return py_trees.common.Status.SUCCESS

        elapsed_time = (self.node.get_clock().now().nanoseconds - self.start_time.nanoseconds) / 1e9
        if elapsed_time > 10.0:
            self.node.get_logger().warn("ConsultGemini: Timeout waiting for response.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')

        self.blackboard = py_trees.blackboard.Client(name="BehaviorTreeNode")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.result_received = False

        self.subscription = self.create_subscription(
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
        self.get_logger().info('Behavior Tree received command. Gemini result received.')
        self.blackboard.result_received = True

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini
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
