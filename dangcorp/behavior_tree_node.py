import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool, String
import py_trees
import py_trees.console as console
import json
import time

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(CheckAnomaly, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        # Check if anomaly is detected (simulated via blackboard set by subscriber)
        if self.blackboard.exists("anomaly_detected") and self.blackboard.anomaly_detected:
            self.node.get_logger().warn(f"[{self.name}] ANOMALY DETECTED!")
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.result_received = False

    def initialise(self):
        self.result_received = False
        self.blackboard.result_received = False # Reset blackboard result

        # Trigger Gemini
        msg = Bool()
        msg.data = True
        self.publisher.publish(msg)
        self.node.get_logger().info(f"[{self.name}] Trigger sent to Gemini Agent.")

        # Stop the robot (optional, but good practice)
        # self.node.stop_robot()

    def update(self):
        # Check if result is received via blackboard (updated by node subscriber)
        if self.blackboard.exists("gemini_result") and self.blackboard.gemini_result:
            self.node.get_logger().info(f"[{self.name}] Result received from Gemini.")
            return py_trees.common.Status.SUCCESS

        self.node.get_logger().info(f"[{self.name}] Waiting for Gemini...")
        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        result = self.blackboard.gemini_result
        if result and result.get('threat_detected'):
            self.node.get_logger().info(f"[{self.name}] CONTAINMENT EXECUTED for {result.get('type')}. Action: {result.get('action')}")
            # Reset anomaly so we can go back to patrol after containment
            # In a real system, we'd wait for sensor reset. Here we auto-reset for demo.
            self.blackboard.anomaly_detected = False
            self.blackboard.gemini_result = None
            return py_trees.common.Status.SUCCESS
        else:
             self.node.get_logger().info(f"[{self.name}] False Alarm. Resuming Patrol.")
             self.blackboard.anomaly_detected = False
             self.blackboard.gemini_result = None
             return py_trees.common.Status.SUCCESS

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(Patrol, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info(f"[{self.name}] Patrolling Waypoints...")
        # Simulate patrol movement commands here if needed
        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard setup
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.anomaly_detected = False
        self.blackboard.gemini_result = None

        # Subscribers
        self.create_subscription(Bool, '/simulated_anomaly', self.anomaly_callback, 10)
        self.create_subscription(String, '/robot/command', self.command_callback, 10)

        # Tree Setup
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Waiting for /simulated_anomaly trigger...')

    def anomaly_callback(self, msg):
        if msg.data:
            self.get_logger().warn("EXTERNAL TRIGGER: Anomaly Detected!")
            self.blackboard.anomaly_detected = True

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.gemini_result = data
            self.get_logger().info("Received Gemini Result on Blackboard.")
        except json.JSONDecodeError:
            pass

    def create_behavior_tree(self):
        # Root Selector
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly("Check Anomaly", self)
        consult_gemini = ConsultGemini("Consult Gemini", self)
        execute_containment = ExecuteContainment("Execute Containment", self)

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol
        patrol = Patrol("Patrol", self)

        root.add_children([emergency_seq, patrol])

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
