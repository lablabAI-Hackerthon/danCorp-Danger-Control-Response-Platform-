import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import py_trees
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.attach_node = node
        self.trigger_pub = self.attach_node.create_publisher(Bool, '/robot/consult_trigger', 10)
        self.command_sub = self.attach_node.create_subscription(String, '/robot/command', self.command_callback, 10)
        self._result_received = False
        self.timeout = 10.0
        self.start_time = None

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self._result_received = True
        except json.JSONDecodeError:
            pass

    def initialise(self):
        self.attach_node.get_logger().info(f"ConsultGemini Initialising... Triggering ReasoningAgent")
        trigger_msg = Bool()
        trigger_msg.data = True
        self.trigger_pub.publish(trigger_msg)
        self._result_received = False
        self.start_time = self.attach_node.get_clock().now()

    def update(self):
        current_time = self.attach_node.get_clock().now()
        time_diff = current_time - self.start_time

        if self._result_received:
            self.attach_node.get_logger().info("ConsultGemini: Result received!")
            self._result_received = False
            return py_trees.common.Status.SUCCESS

        if time_diff.nanoseconds / 1e9 > self.timeout:
            self.attach_node.get_logger().warn("ConsultGemini: Timeout waiting for result.")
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
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # Execute Containment (Mock action)
        execute_containment = py_trees.behaviours.Success(name="Execute_Containment")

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
