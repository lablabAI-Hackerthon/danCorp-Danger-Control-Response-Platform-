import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool
import py_trees
import time
import random

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name=name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.set("sensor_trigger", False)

    def update(self):
        # Simulate a sensor trigger randomly
        if random.random() < 0.1:
            self.blackboard.set("sensor_trigger", True)

        if self.blackboard.get("sensor_trigger"):
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.blackboard = py_trees.blackboard.Client(name=name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.start_time = 0

    def initialise(self):
        self.blackboard.set("result_received", False)
        trigger_msg = Bool()
        trigger_msg.data = True
        self.publisher.publish(trigger_msg)
        self.start_time = time.time()

    def update(self):
        if self.blackboard.get("result_received"):
            return py_trees.common.Status.SUCCESS

        # Timeout logic
        if time.time() - self.start_time > 10.0:
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name=name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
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
        root = py_trees.composites.Selector(name="Root", memory=False)

        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)
        check_anomaly = CheckAnomaly(name="CheckAnomaly")
        consult_gemini = ConsultGemini(name="ConsultGemini", node=self)
        execute_containment = ExecuteContainment(name="ExecuteContainment")
        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = py_trees.behaviours.Running(name="Patrol Waypoints")
        patrol_seq.add_children([patrol_action])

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
