import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import py_trees
import time
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)

    def setup(self, **kwargs):
        pass

    def initialise(self):
        # Simulate sensor triggering with a 5% chance
        if random.random() < 0.05:
            py_trees.blackboard.Blackboard.set("sensor_trigger", True)

    def update(self):
        trigger = py_trees.blackboard.Blackboard.get("sensor_trigger")
        if trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

    def terminate(self, new_status):
        pass

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.start_time = None
        self.timeout = 10.0
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def setup(self, **kwargs):
        pass

    def initialise(self):
        self.start_time = time.time()
        py_trees.blackboard.Blackboard.set("result_received", False)
        # Trigger Gemini
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)

    def update(self):
        result_received = py_trees.blackboard.Blackboard.get("result_received")
        if result_received:
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > self.timeout:
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        pass

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(ExecuteContainment, self).__init__(name)

    def setup(self, **kwargs):
        pass

    def initialise(self):
        pass

    def update(self):
        # Unconditionally reset the sensor trigger
        py_trees.blackboard.Blackboard.set("sensor_trigger", False)
        return py_trees.common.Status.SUCCESS

    def terminate(self, new_status):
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

        # Subscribe to robot commands to know when Gemini has responded
        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        self.get_logger().info('Received response from Gemini.')
        py_trees.blackboard.Blackboard.set("result_received", True)

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies
        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # Execute Containment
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
