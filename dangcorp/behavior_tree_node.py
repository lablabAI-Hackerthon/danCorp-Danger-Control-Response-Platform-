import rclpy
from rclpy.node import Node
import py_trees
import time
from std_msgs.msg import Bool

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(CheckAnomaly, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="CheckAnomaly")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

    def update(self):
        # Check if sensor_trigger is True on the blackboard
        try:
            triggered = self.blackboard.sensor_trigger
        except KeyError:
            triggered = False

        if triggered:
            self.node.get_logger().info("Anomaly Detected!")
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

    def initialise(self):
        self.node.get_logger().info("Triggering Gemini Consultation...")
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.blackboard.result_received = False

    def update(self):
        # In a full implementation, we might wait here until a result is received.
        # For this MVP, we trigger the agent and return SUCCESS so the tree can proceed
        # (or return RUNNING if we wanted to wait).
        # Since the reasoning agent publishes directly to action_controller,
        # we can consider the "consultation request" successful.
        return py_trees.common.Status.SUCCESS

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ExecuteContainment")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        # This is where we would verify the action was taken.
        # For now, we will just reset the sensor trigger to avoid infinite looping
        # in the Emergency Sequence for this demo.
        self.node.get_logger().info("Containment Sequence Initiated. Resetting trigger.")
        self.blackboard.sensor_trigger = False
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard setup
        self.blackboard = py_trees.blackboard.Client(name="MainTree")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.sensor_trigger = False # Default state

        # Subscription to external triggers (e.g., simulated sensor spikes)
        self.subscription = self.create_subscription(
            Bool,
            '/sensor_trigger',
            self.sensor_callback,
            10
        )

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def sensor_callback(self, msg):
        if msg.data:
            self.get_logger().info("External Sensor Trigger Received!")
            self.blackboard.sensor_trigger = True

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Nodes
        check_anomaly = CheckAnomaly("CheckAnomaly", self)
        consult_gemini = ConsultGemini("ConsultGemini", self)
        execute_containment = ExecuteContainment("ExecuteContainment", self)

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
