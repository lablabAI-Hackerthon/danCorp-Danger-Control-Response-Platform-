import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import py_trees
import time
import random
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="Check Anomaly"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        # Simulate a sensor randomly triggering 5% of the time for testing purposes
        if random.random() < 0.05:
            self.blackboard.sensor_trigger = True

        if hasattr(self.blackboard, "sensor_trigger") and self.blackboard.sensor_trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult Gemini", node=None):
        super().__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)

        # Subscribe to actions to see when result is done
        self.subscription = self.node.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

    def command_callback(self, msg):
        try:
            # We just need to know if any command was published, indicating Gemini finished processing
            json.loads(msg.data)
            self.blackboard.result_received = True
        except json.JSONDecodeError:
            pass

    def initialise(self):
        self.blackboard.result_received = False
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.start_time = time.time()
        self.node.get_logger().info('Consulting Gemini (trigger published)...')

    def update(self):
        if self.blackboard.result_received:
            return py_trees.common.Status.SUCCESS
        elif time.time() - self.start_time > 10.0:
            self.node.get_logger().warn('ConsultGemini timeout.')
            return py_trees.common.Status.FAILURE
        else:
            return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="Execute Containment"):
        super().__init__(name)
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        self.blackboard.sensor_trigger = False
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Initialize blackboard
        py_trees.blackboard.Blackboard.enable_dict_access()
        blackboard = py_trees.blackboard.Client(name="Global")
        blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        blackboard.sensor_trigger = False
        blackboard.result_received = False

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly()
        consult_gemini = ConsultGemini(node=self)
        execute_containment = ExecuteContainment()

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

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
