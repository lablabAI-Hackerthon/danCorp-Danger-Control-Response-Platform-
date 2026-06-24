import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import String, Bool
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = None

    def setup(self):
        self.node.get_logger().info(f"Setting up ConsultGemini behavior '{self.name}'")
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def update(self):
        # Trigger Gemini if not already waiting for a result
        if not hasattr(self, 'trigger_sent') or not self.trigger_sent:
            msg = Bool()
            msg.data = True
            self.publisher.publish(msg)
            self.node.get_logger().info("ConsultGemini: Trigger sent to Gemini.")
            self.trigger_sent = True
            self.start_time = self.node.get_clock().now()

        # Check blackboard for result
        result = self.node.blackboard.get("result_received")
        if result:
            self.node.get_logger().info("ConsultGemini: Result received.")
            self.node.blackboard.unset("result_received")
            self.trigger_sent = False # reset for next time
            return py_trees.common.Status.SUCCESS

        # Check timeout
        current_time = self.node.get_clock().now()
        time_diff = current_time - self.start_time
        if time_diff.nanoseconds / 1e9 > 10.0:
            self.node.get_logger().warn("ConsultGemini: Timeout waiting for result.")
            self.trigger_sent = False # reset
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.blackboard = py_trees.blackboard.Client(name="BehaviorTree")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        self.subscription = self.create_subscription(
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
            command_data = json.loads(msg.data)
            # The node published a JSON to /robot/command
            # Update blackboard so ConsultGemini behavior can succeed
            self.blackboard.set("result_received", command_data)
            self.get_logger().info("Received result from Gemini, updated blackboard.")
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode command JSON in behavior tree')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always true for now to trigger Gemini in tests)
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected")

        # Consult Gemini
        consult_gemini = ConsultGemini(name="consult_gemini", node=self)

        # Execute Containment (Mock action)
        execute_containment = py_trees.behaviours.Success(name="execute_containment")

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
