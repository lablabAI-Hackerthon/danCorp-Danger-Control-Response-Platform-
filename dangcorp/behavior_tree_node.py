import rclpy
from rclpy.node import Node
import py_trees
import time
import random
from std_msgs.msg import String

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="CheckAnomalyClient")
        self.blackboard.register_key("sensor_trigger", access=py_trees.common.Access.READ)

    def update(self):
        # Simulate a sensor triggering randomly if not already triggered
        if not self.blackboard.get("sensor_trigger"):
            if random.random() < 0.05: # 5% chance per tick
                self.blackboard.set("sensor_trigger", True, overwrite=True)

        if self.blackboard.get("sensor_trigger"):
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="ConsultGemini", node=None):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ConsultGeminiClient")
        self.blackboard.register_key("result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key("result_received", access=py_trees.common.Access.WRITE)
        self.trigger_pub = None
        self.start_time = 0

    def setup(self, **kwargs):
        if self.node:
            self.trigger_pub = self.node.create_publisher(String, '/consult_gemini_trigger', 10)

    def initialise(self):
        if self.node and self.trigger_pub:
            msg = String()
            msg.data = "Trigger"
            self.trigger_pub.publish(msg)
        self.blackboard.set("result_received", False, overwrite=True)
        self.start_time = time.time()

    def update(self):
        # Wait up to 10 seconds for result
        if self.blackboard.get("result_received"):
            return py_trees.common.Status.SUCCESS
        if time.time() - self.start_time > 10.0:
            return py_trees.common.Status.FAILURE
        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="ExecuteContainment"):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="ExecuteContainmentClient")
        self.blackboard.register_key("sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        self.blackboard.set("sensor_trigger", False, overwrite=True)
        return py_trees.common.Status.SUCCESS


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')

        # Initialize blackboard variables
        py_trees.blackboard.Blackboard.set("sensor_trigger", False)
        py_trees.blackboard.Blackboard.set("result_received", False)

        # Subscribe to robot command to know when result is received
        self.cmd_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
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
