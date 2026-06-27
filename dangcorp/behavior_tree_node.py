import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, publisher):
        super(ConsultGemini, self).__init__(name)
        self.publisher = publisher
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        # register_key for WRITE is done in the callback client
        self.start_time = None

    def initialise(self):
        self.attach_node.get_logger().info(f"{self.name} initialising. Triggering Gemini Agent.")
        trigger_msg = Bool()
        trigger_msg.data = True
        self.publisher.publish(trigger_msg)
        self.start_time = self.attach_node.get_clock().now()

    def update(self):
        if self.blackboard.exists("result_received"):
            self.attach_node.get_logger().info(f"{self.name} received result from Gemini.")
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        elapsed_time = (self.attach_node.get_clock().now() - self.start_time).nanoseconds / 1e9
        if elapsed_time > 10.0:
            self.attach_node.get_logger().error(f"{self.name} timed out waiting for Gemini response.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        # Create one blackboard client for the callback to use
        self.bb_client = py_trees.blackboard.Client(name="CommandListener")
        self.bb_client.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        # Provide node reference to behaviors that need it for clock
        for node in self.root.iterate():
            node.attach_node = self

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.bb_client.result_received = data
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode command JSON")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini (Custom action)
        consult_gemini = ConsultGemini(name="Consult_Gemini", publisher=self.trigger_pub)

        execute_containment = py_trees.behaviours.Success(name="Execute_Containment") # Placeholder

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
