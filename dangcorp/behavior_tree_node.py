import rclpy
from rclpy.node import Node
import py_trees
from py_trees.blackboard import Blackboard
from std_msgs.msg import Bool
import time
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="Check Anomaly"):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = Blackboard()
        self.blackboard.set("sensor_trigger", False)

    def update(self):
        # Simulate a sensor trigger via random probability
        if random.random() < 0.05:
            self.blackboard.set("sensor_trigger", True)

        if self.blackboard.get("sensor_trigger"):
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="Consult Gemini"):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = Blackboard()
        self.trigger_pub = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.start_time = None

    def initialise(self):
        self.blackboard.set("result_received", False)
        self.start_time = time.time()
        # Publish trigger
        trigger_msg = Bool()
        trigger_msg.data = True
        self.trigger_pub.publish(trigger_msg)

    def update(self):
        if self.blackboard.get("result_received"):
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > 10.0:
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="Execute Containment"):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = Blackboard()

    def update(self):
        # Unconditionally reset the sensor trigger to prevent infinite loops
        self.blackboard.set("sensor_trigger", False)
        return py_trees.common.Status.SUCCESS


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

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def create_behavior_tree(self):
        # Root must be a Selector with memory=False
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Custom Behaviours
        anomaly_detected = CheckAnomaly(name="Anomaly Detected?")
        consult_gemini = ConsultGemini(self, name="Consult_Gemini")
        execute_containment = ExecuteContainment(name="Execute_Containment")

        # Threat Confirmed? (Mock action for completeness from architecture diagram)
        threat_confirmed = py_trees.behaviours.Success(name="Threat Confirmed?")

        emergency_seq.add_children([anomaly_detected, consult_gemini, threat_confirmed, execute_containment])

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
