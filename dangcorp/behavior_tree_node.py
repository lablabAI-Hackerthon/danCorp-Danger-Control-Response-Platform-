import rclpy
from rclpy.node import Node
import py_trees
import time
import json
from std_msgs.msg import String, Bool
from geometry_msgs.msg import Twist

class AnomalyDetected(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(AnomalyDetected, self).__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()
        self.start_time = time.time()
        # Mock anomaly trigger time (e.g., 10 seconds after start)
        self.anomaly_time = 10.0

    def update(self):
        # In a real scenario, this would check a sensor topic or a blackboard variable set by a subscriber
        # For simulation MVP, we trigger it after N seconds
        elapsed = time.time() - self.start_time
        if elapsed > self.anomaly_time:
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def initialise(self):
        self.node.get_logger().info("Consulting Gemini: Pausing Robot & Triggering Agent...")

        # Pause Robot
        stop_msg = Twist()
        self.node.cmd_vel_pub.publish(stop_msg)

        # Trigger Reasoning Agent
        trigger_msg = Bool()
        trigger_msg.data = True
        self.node.trigger_pub.publish(trigger_msg)

        # Reset result status
        self.blackboard.result_received = False
        self.blackboard.threat_detected = False
        self.blackboard.threat_type = None
        self.blackboard.action = None

    def update(self):
        # Check blackboard for result
        if hasattr(self.blackboard, "result_received") and self.blackboard.result_received:
             self.node.get_logger().info(f"Gemini Consultation Complete. Threat: {self.blackboard.threat_detected}")
             return py_trees.common.Status.SUCCESS

        return py_trees.common.Status.RUNNING

class ThreatCheck(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(ThreatCheck, self).__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        if hasattr(self.blackboard, "threat_detected") and self.blackboard.threat_detected:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        action = getattr(self.blackboard, "action", "Unknown")
        threat_type = getattr(self.blackboard, "threat_type", "Unknown")
        self.node.get_logger().info(f"Containment Executing... Action: {action} for {threat_type}")
        # The ReasoningAgent already published the command to ActionController.
        # This node serves as a confirmation/logging step in the BT.
        return py_trees.common.Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Publishers
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        # Subscribers
        self.result_sub = self.create_subscription(String, '/robot/command', self.result_callback, 10)

        # Blackboard
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.result_received = False

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(0.5, self.tick) # Tick every 0.5 seconds
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def result_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.threat_type = data.get('type')
            self.blackboard.action = data.get('action')
            self.blackboard.result_received = True
            self.get_logger().info("Received result from Reasoning Agent.")
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode JSON from Reasoning Agent")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # 1. Anomaly Detected?
        anomaly_detected = AnomalyDetected(name="Anomaly Detected?")

        # 2. Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # 3. Threat Confirmed?
        threat_check = ThreatCheck(name="Threat Confirmed?")

        # 4. Execute Containment
        execute_containment = ExecuteContainment(name="Execute_Containment", node=self)

        emergency_seq.add_children([anomaly_detected, consult_gemini, threat_check, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)

        class Patrol(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super(Patrol, self).__init__(name)
            def update(self):
                # print("Patrolling...")
                return py_trees.common.Status.RUNNING

        patrol_action = Patrol(name="Patrol Waypoints")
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
