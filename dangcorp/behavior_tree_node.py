import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def update(self):
        self.node.get_logger().info(f"Executing Consult_Gemini...")
        blackboard = py_trees.blackboard.Blackboard()

        if blackboard.exists("result_received") and blackboard.result_received:
            self.node.get_logger().info("Gemini consultation completed.")
            # reset for next time
            blackboard.result_received = False
            return py_trees.common.Status.SUCCESS

        if not hasattr(self, 'triggered') or not self.triggered:
            trigger_msg = Bool()
            trigger_msg.data = True
            self.publisher.publish(trigger_msg)
            self.triggered = True
            self.start_time = self.node.get_clock().now()

        current_time = self.node.get_clock().now()
        time_diff = (current_time.nanoseconds - self.start_time.nanoseconds) / 1e9

        if time_diff > 10.0:
            self.node.get_logger().warn("Gemini consultation timed out.")
            self.triggered = False
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Subscribe to command topic to know when Gemini is done
        self.create_subscription(String, '/robot/command', self.command_callback, 10)

        # Initialize blackboard
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.set("result_received", False)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        # Gemini responded
        self.blackboard.set("result_received", True)

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini (Mock action)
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
