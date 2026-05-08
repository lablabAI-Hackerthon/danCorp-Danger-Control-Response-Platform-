import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import random
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Client(name=name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)
        # We need write access for testing/mocking purposes
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        # Read from blackboard
        try:
            trigger = self.blackboard.sensor_trigger
        except KeyError:
            trigger = False

        # Random probability check to simulate a sensor for testing
        if random.random() < 0.05:  # 5% chance of anomaly per tick
            trigger = True
            self.blackboard.sensor_trigger = True

        if trigger:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="ConsultGemini", node=None):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name=name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.start_time = None
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def initialise(self):
        self.blackboard.result_received = False
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.node.get_logger().info("ConsultGemini initialized. Trigger published.")
        self.start_time = self.node.get_clock().now()

    def update(self):
        try:
            result_received = self.blackboard.result_received
        except KeyError:
            result_received = False

        if result_received:
            # Reset trigger for next time
            self.blackboard.sensor_trigger = False
            return py_trees.common.Status.SUCCESS

        # Timeout after 10 seconds
        if self.start_time is not None:
            now = self.node.get_clock().now()
            duration_sec = (now.nanoseconds - self.start_time.nanoseconds) / 1e9
            if duration_sec > 10.0:
                self.node.get_logger().warn("ConsultGemini timed out.")
                self.blackboard.sensor_trigger = False
                return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.subscription_command = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.blackboard = py_trees.blackboard.Client(name="BehaviorTreeNode")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.result_received = False

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        self.get_logger().info("Received command from reasoning agent, updating blackboard.")
        self.blackboard.result_received = True

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies
        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")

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
