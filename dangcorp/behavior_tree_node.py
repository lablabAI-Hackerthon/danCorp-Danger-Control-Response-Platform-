import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", node=None):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()
        self.trigger_pub = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.start_time = None

    def setup(self, **kwargs):
        pass

    def initialise(self):
        self.node.get_logger().info('Action: Pause robot position.')
        trigger_msg = Bool()
        trigger_msg.data = True
        self.trigger_pub.publish(trigger_msg)
        self.node.get_logger().info('Action: Sent trigger to Gemini Reasoning Agent.')
        self.start_time = self.node.get_clock().now()

    def update(self):
        if self.blackboard.exists("result_received"):
            self.node.get_logger().info('Action: Received result from Gemini.')
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        if self.start_time:
            time_diff = self.node.get_clock().now() - self.start_time
            if time_diff.nanoseconds / 1e9 > 10.0:
                self.node.get_logger().warn('ConsultGemini timeout!')
                return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        pass

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')
        self.blackboard = py_trees.blackboard.Blackboard()

        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10
        )

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        self.blackboard.set("result_received", msg.data)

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
