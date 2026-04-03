import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import time
import random
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)

    def update(self):
        # Simulate a sensor triggering an anomaly with random probability
        # Or read from blackboard if another node populated it
        sensor_trigger = self.attach_blackboard_client(name="sensor_client")
        sensor_trigger.register_key("sensor_trigger", access=py_trees.common.Access.READ)

        # for testing, simulate sensor
        if random.random() < 0.1:
            # mock set
            pass

        # The prompt mentions using random probability check to set the sensor_trigger key to True for testing purposes
        blackboard = py_trees.blackboard.Client(name="mock_sensor")
        blackboard.register_key("sensor_trigger", access=py_trees.common.Access.WRITE)
        if random.random() < 0.05: # Simulating sensor
             blackboard.sensor_trigger = True

        trigger = False
        try:
            trigger = sensor_trigger.sensor_trigger
        except KeyError:
            pass

        if trigger:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)

    def initialise(self):
        self.blackboard = self.attach_blackboard_client(name="gemini_client")
        self.blackboard.register_key("result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.result_received = False

        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.start_time = time.time()

    def update(self):
        result_received = False
        try:
            result_received = self.blackboard.result_received
        except KeyError:
            pass

        if result_received:
            return py_trees.common.Status.SUCCESS

        if time.time() - self.start_time > 10.0:
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = self.attach_blackboard_client(name="containment_client")
        self.blackboard.register_key("sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        self.blackboard.sensor_trigger = False
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Subscribe to robot command to update result_received
        self.subscription = self.create_subscription(String, '/robot/command', self.command_callback, 10)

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
            blackboard = py_trees.blackboard.Client(name="cmd_client")
            blackboard.register_key("result_received", access=py_trees.common.Access.WRITE)
            blackboard.result_received = True
        except json.JSONDecodeError:
            pass

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        anomaly_detected = CheckAnomaly(name="CheckAnomaly")
        consult_gemini = ConsultGemini(name="ConsultGemini", node=self)
        execute_containment = ExecuteContainment(name="ExecuteContainment")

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
