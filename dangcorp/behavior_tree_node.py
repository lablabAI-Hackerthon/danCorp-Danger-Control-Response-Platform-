import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.attach_node = node
        # Set up blackboard
        self.blackboard = self.attach_blackboard_client(name=name)
        self.blackboard.register_key("threat_detected", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key("action", access=py_trees.common.Access.WRITE)

        # Communication
        self.trigger_pub = self.attach_node.create_publisher(Bool, '/reasoning_trigger', 10)
        self.command_sub = self.attach_node.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self._result_received = False
        self._start_time = None

    def command_callback(self, msg):
        import json
        try:
            data = json.loads(msg.data)
            # Write to blackboard
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.action = data.get('action', '')
            self._result_received = True
        except json.JSONDecodeError:
            self.attach_node.get_logger().error("Failed to decode command in ConsultGemini")

    def initialise(self):
        self.attach_node.get_logger().info("ConsultGemini: Sending trigger to Reasoning Agent...")
        msg = Bool()
        msg.data = True
        self.trigger_pub.publish(msg)
        self._result_received = False
        self._start_time = self.attach_node.get_clock().now()

    def update(self):
        if self._result_received:
            self.attach_node.get_logger().info("ConsultGemini: Received response from Reasoning Agent.")
            return py_trees.common.Status.SUCCESS

        # Timeout check
        current_time = self.attach_node.get_clock().now()
        time_diff = current_time - self._start_time
        if time_diff.nanoseconds > 10 * 1e9: # 10 seconds
            self.attach_node.get_logger().warn("ConsultGemini: Timeout waiting for Reasoning Agent.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        # We need to unset variables if we succeed to not immediately loop again
        if new_status == py_trees.common.Status.SUCCESS:
             # Just an example of how to reset if needed
             pass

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

        # Consult Gemini using our new custom node
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # Execute Containment (Mock Action)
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
