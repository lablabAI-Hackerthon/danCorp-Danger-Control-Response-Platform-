import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import time
import random
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super(CheckAnomaly, self).__init__(name)

    def setup(self, **kwargs):
        pass

    def initialise(self):
        pass

    def update(self):
        # Simulate a sensor probability check for testing
        if random.random() < 0.1:  # 10% chance to simulate a trigger
            py_trees.blackboard.Blackboard.set("sensor_trigger", True)

        sensor_trigger = py_trees.blackboard.Blackboard.get("sensor_trigger")
        if sensor_trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

    def terminate(self, new_status):
        pass

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="ConsultGemini", node=None):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def setup(self, **kwargs):
        pass

    def initialise(self):
        py_trees.blackboard.Blackboard.set("result_received", False)
        self.start_time = time.time()

        # Trigger Gemini
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.node.get_logger().info('Published to /consult_gemini_trigger')

    def update(self):
        result_received = py_trees.blackboard.Blackboard.get("result_received")
        if result_received:
            return py_trees.common.Status.SUCCESS

        # Wait up to 10 seconds for response
        if time.time() - self.start_time > 10.0:
            self.node.get_logger().warn('ConsultGemini timeout!')
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        pass

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="ExecuteContainment"):
        super(ExecuteContainment, self).__init__(name)

    def update(self):
        # This is handled by action controller, but we return success to finish sequence
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Subscribe to /robot/command to update result_received
        self.command_sub = self.create_subscription(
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
        self.get_logger().info("Received command, marking result_received=True")
        py_trees.blackboard.Blackboard.set("result_received", True)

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
