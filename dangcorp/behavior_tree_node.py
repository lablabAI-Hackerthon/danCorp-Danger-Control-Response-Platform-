import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", attach_node=None):
        super().__init__(name)
        self.attach_node = attach_node
        self.trigger_pub = None
        self.result_sub = None
        self._result_received = False
        self.blackboard = py_trees.blackboard.Client(name="ConsultGeminiClient")
        self.blackboard.register_key(key="threat_confirmed", access=py_trees.common.Access.WRITE)
        self.start_time = None

    def setup(self, **kwargs):
        if self.attach_node:
            self.trigger_pub = self.attach_node.create_publisher(Bool, '/reasoning_trigger', 10)
            self.result_sub = self.attach_node.create_subscription(
                String, '/robot/command', self.command_callback, 10)

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            threat = data.get('threat_detected', False)
            self.blackboard.threat_confirmed = threat
            self._result_received = True
        except json.JSONDecodeError:
            if self.attach_node:
                self.attach_node.get_logger().error("Invalid JSON received from Gemini")

    def initialise(self):
        self._result_received = False
        self.blackboard.unset("threat_confirmed")
        if self.trigger_pub:
            msg = Bool()
            msg.data = True
            self.trigger_pub.publish(msg)
        if self.attach_node:
            self.start_time = self.attach_node.get_clock().now()

    def update(self):
        if self._result_received:
            return py_trees.common.Status.SUCCESS

        if self.attach_node and self.start_time:
            current_time = self.attach_node.get_clock().now()
            if (current_time - self.start_time).nanoseconds > 10 * 1e9:
                return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="Execute_Containment"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="ContainmentClient")
        self.blackboard.register_key(key="threat_confirmed", access=py_trees.common.Access.READ)

    def update(self):
        # We only act if there is a threat
        if self.blackboard.exists("threat_confirmed") and self.blackboard.threat_confirmed:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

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
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected") # Placeholder

        # Consult Gemini
        consult_gemini = ConsultGemini(name="consult_gemini", attach_node=self)

        # Execute Containment
        execute_containment = ExecuteContainment(name="execute_containment")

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
