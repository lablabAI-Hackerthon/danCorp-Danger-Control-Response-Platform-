import rclpy
from rclpy.node import Node
import py_trees
import time
import random
from std_msgs.msg import Bool, String
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()

    def setup(self, **kwargs):
        pass

    def initialise(self):
        # Simulate a sensor checking for anomalies
        if random.random() < 0.2: # 20% chance of anomaly for testing
            self.blackboard.set("sensor_trigger", True)
        else:
            self.blackboard.set("sensor_trigger", False)

    def update(self):
        sensor_trigger = self.blackboard.get("sensor_trigger")
        if sensor_trigger:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="ConsultGemini", node=None):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()
        self.publisher = None
        self.start_time = None
        self.timeout = 10.0 # 10 seconds timeout

    def setup(self, **kwargs):
        if self.node:
            self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def initialise(self):
        if self.publisher:
            msg = Bool()
            msg.data = True
            self.publisher.publish(msg)

        self.blackboard.set("result_received", False)
        self.start_time = self.node.get_clock().now()

    def update(self):
        result_received = self.blackboard.get("result_received")
        if result_received:
            return py_trees.common.Status.SUCCESS

        # Check timeout using ROS clock
        current_time = self.node.get_clock().now()
        # Direct subtraction of nanoseconds and division to avoid rclpy.duration issues
        elapsed_seconds = (current_time.nanoseconds - self.start_time.nanoseconds) / 1e9

        if elapsed_seconds > self.timeout:
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Setup blackboard and subscriber for Gemini results
        self.blackboard = py_trees.blackboard.Client(name="BT Client")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

        self.subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)

        # Setup tree with the node reference for ROS interaction
        try:
            self.behaviour_tree.setup(timeout=15, node=self)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        try:
            # We just need to know we got a valid response
            json.loads(msg.data)
            self.blackboard.result_received = True
            self.get_logger().info("Gemini result received. Updating blackboard.")
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode Gemini response JSON')

    def create_behavior_tree(self):
        # Root (Selector)
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies using the new custom behavior
        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")

        # Consult Gemini using the new custom behavior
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
