import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import time

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name="CheckAnomaly"):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="CheckAnomaly")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

    def update(self):
        if self.blackboard.exists("sensor_trigger") and self.blackboard.sensor_trigger:
             return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="ExecuteContainment"):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="ExecuteContainment")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        # Perform containment
        # In a real system, this would trigger actions via action_controller
        # For this skeleton, we assume the command was already sent by ReasoningAgent
        # and here we just confirm completion and reset state.

        # Reset the trigger so we don't loop forever
        self.blackboard.sensor_trigger = False
        return py_trees.common.Status.SUCCESS

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, node, name="ConsultGemini"):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.trigger_pub = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.sent_trigger = False

    def initialise(self):
        self.sent_trigger = False
        self.blackboard.result_received = False
        self.node.get_logger().info("Consulting Gemini: Initializing...")

    def update(self):
        if not self.sent_trigger:
            msg = Bool()
            msg.data = True
            self.trigger_pub.publish(msg)
            self.sent_trigger = True
            self.node.get_logger().info("Consulting Gemini: Trigger Sent.")
            return py_trees.common.Status.RUNNING

        # Check if result received
        if self.blackboard.exists("result_received") and self.blackboard.result_received:
             self.node.get_logger().info("Consulting Gemini: Result Received!")
             return py_trees.common.Status.SUCCESS

        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard setup
        self.blackboard = py_trees.blackboard.Client(name="Global")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

        # Initial state
        self.blackboard.result_received = False
        self.blackboard.sensor_trigger = False

        # Subscriptions
        self.create_subscription(String, '/robot/command', self.command_callback, 10)

        # Create a timer to simulate an anomaly after 10 seconds
        self.create_timer(10.0, self.simulate_anomaly)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        self.get_logger().info("Received command from Gemini/Agent.")
        self.blackboard.result_received = True

    def simulate_anomaly(self):
        # One-time simulation of anomaly detection
        if not self.blackboard.sensor_trigger:
            self.get_logger().info("SIMULATION: Anomaly Detected by Sensors!")
            self.blackboard.sensor_trigger = True

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies
        anomaly_detected = CheckAnomaly(name="Check Anomaly")

        # Consult Gemini
        # We pass 'self' (the node) to the behaviour so it can publish
        consult_gemini = ConsultGemini(node=self, name="Consult Gemini")

        # Execute Containment (Mock)
        execute_containment = ExecuteContainment(name="Execute Containment")

        emergency_seq.add_children([anomaly_detected, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = py_trees.behaviours.Running(name="Patrol Waypoints")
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
