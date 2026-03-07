import rclpy
from rclpy.node import Node
import py_trees
import time
import random
from std_msgs.msg import Bool
from std_msgs.msg import String
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="Check Anomaly", node=None):
        super().__init__(name)
        self.node = node

    def setup(self, **kwargs):
        pass

    def initialise(self):
        pass

    def update(self):
        # Simulate sensor with random probability
        # In a real system, this would read from actual sensors
        blackboard = py_trees.blackboard.Blackboard()
        if random.random() < 0.05: # 5% chance of anomaly per tick for testing
            blackboard.set("sensor_trigger", True)
            if self.node:
                self.node.get_logger().info('Anomaly simulated! trigger set to True')
            return py_trees.common.Status.SUCCESS

        trigger = blackboard.get("sensor_trigger")
        if trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

    def terminate(self, new_status):
        pass

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult Gemini", node=None):
        super().__init__(name)
        self.node = node
        if self.node:
            self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.timeout = 10.0 # wait max 10 seconds for result
        self.start_time = 0

    def setup(self, **kwargs):
        pass

    def initialise(self):
        blackboard = py_trees.blackboard.Blackboard()
        blackboard.set("result_received", False)
        blackboard.set("threat_detected", False)
        self.start_time = time.time()
        if self.node and hasattr(self, 'publisher'):
            msg = Bool()
            msg.data = True
            self.publisher.publish(msg)
            self.node.get_logger().info('Published trigger to /consult_gemini_trigger. Halting for analysis...')

    def update(self):
        blackboard = py_trees.blackboard.Blackboard()
        if blackboard.get("result_received"):
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > self.timeout:
            if self.node:
                self.node.get_logger().warn('ConsultGemini timed out')
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        pass

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="Execute Containment", node=None):
        super().__init__(name)
        self.node = node

    def setup(self, **kwargs):
        pass

    def initialise(self):
        pass

    def update(self):
        # Action execution is handled by ActionController
        # Here we just reset the trigger to prevent infinite loops
        blackboard = py_trees.blackboard.Blackboard()
        if not blackboard.get("threat_detected"):
            blackboard.set("sensor_trigger", False)
            return py_trees.common.Status.SUCCESS

        blackboard.set("sensor_trigger", False)
        blackboard.set("threat_detected", False)
        if self.node:
            self.node.get_logger().info('Containment initiated, resetting sensor_trigger')
        return py_trees.common.Status.SUCCESS

    def terminate(self, new_status):
        pass

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')

        self.subscription = self.create_subscription(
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
        try:
            data = json.loads(msg.data)
            blackboard = py_trees.blackboard.Blackboard()
            blackboard.set("result_received", True)
            if data.get('threat_detected'):
                blackboard.set("threat_detected", True)
        except json.JSONDecodeError:
            self.get_logger().error('Failed to decode JSON from /robot/command')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="Check Anomaly", node=self)
        consult_gemini = ConsultGemini(name="Consult Gemini", node=self)
        execute_containment = ExecuteContainment(name="Execute Containment", node=self)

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
