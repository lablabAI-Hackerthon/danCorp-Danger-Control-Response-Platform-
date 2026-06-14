import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import String, Bool
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.trigger_publisher = node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def update(self):
        result_received = self.blackboard.get('result_received')
        if result_received:
            self.blackboard.unset('result_received')
            return py_trees.common.Status.SUCCESS

        # If not received, and we are just starting, trigger it
        if self.status != py_trees.common.Status.RUNNING:
            msg = Bool()
            msg.data = True
            self.trigger_publisher.publish(msg)
            return py_trees.common.Status.RUNNING

        return py_trees.common.Status.RUNNING

    def setup(self, **kwargs):
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key='result_received', access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key='result_received', access=py_trees.common.Access.READ)

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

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
            data = json.loads(msg.data)
            if data:
                # Update blackboard
                blackboard = py_trees.blackboard.Client(name="CommandCallback")
                blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
                blackboard.set("result_received", True)
        except json.JSONDecodeError:
            pass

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
