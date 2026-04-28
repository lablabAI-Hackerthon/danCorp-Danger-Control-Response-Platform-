import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import time
import random
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="Check Anomaly"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        # Simulate an anomaly occasionally or rely on the blackboard
        sensor_trigger = self.blackboard.get("sensor_trigger")
        if sensor_trigger is None:
            # Random probability check to simulate a sensor trigger (10% chance)
            sensor_trigger = random.random() < 0.1
            self.blackboard.set("sensor_trigger", sensor_trigger)

        if sensor_trigger:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult Gemini", node=None):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def initialise(self):
        self.blackboard.set("result_received", False)
        # Trigger the reasoning agent
        trigger_msg = Bool()
        trigger_msg.data = True
        self.node.trigger_pub.publish(trigger_msg)
        self.start_time = time.time()
        self.node.get_logger().info("Consult_Gemini initialized, waiting for response...")

    def update(self):
        result_received = self.blackboard.get("result_received")
        if result_received:
            # We got a response, clear trigger to avoid multiple API calls
            self.blackboard.set("sensor_trigger", False)
            return py_trees.common.Status.SUCCESS

        # Timeout after 10 seconds
        if time.time() - self.start_time > 10.0:
            self.node.get_logger().warn("Consult_Gemini timeout")
            self.blackboard.set("sensor_trigger", False)
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="Execute Containment"):
        super().__init__(name)

    def update(self):
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Publisher to trigger reasoning agent
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        # Subscription to monitor Gemini responses
        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.set("sensor_trigger", False)
        self.blackboard.set("result_received", False)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        self.get_logger().info("Received command, marking result_received=True")
        self.blackboard.set("result_received", True)

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)
        execute_containment = ExecuteContainment(name="Execute_Containment")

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
