import rclpy
from rclpy.node import Node
import py_trees

from std_msgs.msg import Bool, String

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini"):
        super().__init__(name)
        self.node = None

    def setup(self, **kwargs):
        try:
            self.node = kwargs['node']
        except KeyError:
            pass
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.blackboard = self.attach_blackboard_client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

    def initialise(self):
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.start_time = self.node.get_clock().now()

    def update(self):
        if getattr(self.blackboard, "result_received", False):
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        now = self.node.get_clock().now()
        if (now.nanoseconds - self.start_time.nanoseconds) / 1e9 > 10.0:
            self.node.get_logger().warn("ConsultGemini timed out.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15, node=self)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        if not hasattr(self.behaviour_tree.root, 'blackboard'):
            self.behaviour_tree.root.blackboard = py_trees.blackboard.Client(name="CommandListener")
            self.behaviour_tree.root.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        self.behaviour_tree.root.blackboard.result_received = True
        self.get_logger().info('Received result from Gemini.')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini (Mock action)
        consult_gemini = ConsultGemini(name="Consult_Gemini") # Placeholder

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
