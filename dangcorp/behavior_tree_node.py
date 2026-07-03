import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", attach_node=None):
        super(ConsultGemini, self).__init__(name)
        self.attach_node = attach_node
        self.blackboard = self.attach_blackboard_client(name=self.name)
        self.blackboard.register_key(key="anomaly", access=py_trees.common.Access.WRITE)
        self._result_received = False

    def setup(self, **kwargs):
        if self.attach_node:
            self.trigger_pub = self.attach_node.create_publisher(Bool, '/reasoning_trigger', 10)
            self.result_sub = self.attach_node.create_subscription(String, '/robot/command', self.result_callback, 10)
        return True

    def result_callback(self, msg):
        self._result_received = True

    def initialise(self):
        self._result_received = False
        self.start_time = self.attach_node.get_clock().now()
        # Trigger the reasoning agent
        msg = Bool()
        msg.data = True
        self.trigger_pub.publish(msg)

    def update(self):
        if self._result_received:
            # Unset anomaly so we don't get stuck in a loop
            self.blackboard.unset("anomaly")
            return py_trees.common.Status.SUCCESS

        current_time = self.attach_node.get_clock().now()
        time_elapsed = (current_time - self.start_time).nanoseconds / 1e9

        if time_elapsed > 10.0:
            self.attach_node.get_logger().warn("Gemini timeout.")
            self.blackboard.unset("anomaly")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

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

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini (Mock action)
        consult_gemini = ConsultGemini(name="Consult_Gemini", attach_node=self)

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
