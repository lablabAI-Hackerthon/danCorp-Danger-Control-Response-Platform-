import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import time
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)

    def update(self):
        # Simulate a random anomaly trigger (probability check)
        # In a real scenario, this would check sensor readings
        if random.random() < 0.05: # 5% chance of anomaly per tick
            py_trees.blackboard.Blackboard.set("sensor_trigger", True)

        sensor_trigger = py_trees.blackboard.Blackboard.get("sensor_trigger")
        if sensor_trigger:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.trigger_pub = node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.start_time = None
        self.timeout = 10.0 # Wait max 10 seconds for result

    def initialise(self):
        # Trigger the reasoning agent
        msg = Bool()
        msg.data = True
        self.trigger_pub.publish(msg)
        py_trees.blackboard.Blackboard.set("result_received", False)
        self.start_time = time.time()
        self.node.get_logger().info("Consulting Gemini: Trigger Sent.")

    def update(self):
        result_received = py_trees.blackboard.Blackboard.get("result_received")
        if result_received:
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > self.timeout:
            self.node.get_logger().warn("Consulting Gemini: Timeout.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        # The actual execution is handled by ActionController listening to /robot/command
        # We just need to reset the trigger to avoid an infinite loop
        py_trees.blackboard.Blackboard.set("sensor_trigger", False)
        self.node.get_logger().info("Containment Executed. Resetting sensor_trigger.")
        return py_trees.common.Status.SUCCESS


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')

        # Subscribe to commands to know when Gemini has finished thinking
        self.cmd_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        # Initialize Blackboard
        py_trees.blackboard.Blackboard.set("sensor_trigger", False)
        py_trees.blackboard.Blackboard.set("result_received", False)

        self.get_logger().info('Initializing Behavior Tree...')
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        py_trees.blackboard.Blackboard.set("result_received", True)

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)
        execute_containment = ExecuteContainment(name="Execute_Containment", node=self)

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
