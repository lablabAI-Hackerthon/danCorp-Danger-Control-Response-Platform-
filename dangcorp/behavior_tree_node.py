import rclpy
from rclpy.node import Node
import py_trees
import time
import json
from std_msgs.msg import String, Empty, Bool
from geometry_msgs.msg import Twist

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard setup
        self.blackboard = py_trees.blackboard.Client(name="Global")
        self.blackboard.register_key(key="anomaly_detected", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="gemini_result", access=py_trees.common.Access.WRITE)
        self.blackboard.anomaly_detected = False
        self.blackboard.gemini_result = None

        # Publishers
        self.trigger_pub = self.create_publisher(Empty, '/gemini/trigger', 10)
        self.cmd_vel_pub = self.create_publisher(Twist, '/cmd_vel', 10)

        # Subscribers
        self.create_subscription(String, '/robot/command', self.command_callback, 10)
        self.create_subscription(Bool, '/mock_anomaly', self.anomaly_callback, 10)

        # Build Tree
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(0.1, self.tick) # 10Hz
        self.get_logger().info('Behavior Tree Initialized. Waiting for anomalies...')

    def anomaly_callback(self, msg):
        self.blackboard.anomaly_detected = msg.data
        if msg.data:
            self.get_logger().info("Anomaly signal received!")

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.gemini_result = data
            self.get_logger().info(f"Received Gemini Result: {data}")
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode JSON from /robot/command")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # --- Emergency Sequence ---
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # 1. Anomaly Detected?
        anomaly_check = AnomalyDetected(name="Anomaly Detected?", blackboard=self.blackboard)

        # 2. Consult Gemini
        consult_gemini = ConsultGemini(name="Consult Gemini", node=self, blackboard=self.blackboard)

        # 3. Check Threat & Execute
        execute_containment = ExecuteContainment(name="Execute Containment", node=self, blackboard=self.blackboard)

        emergency_seq.add_children([anomaly_check, consult_gemini, execute_containment])

        # --- Patrol Sequence ---
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = Patrol(name="Patrol Waypoints", node=self)
        patrol_seq.add_children([patrol_action])

        # --- Idle ---
        idle = py_trees.behaviours.Success(name="Idle")

        root.add_children([emergency_seq, patrol_seq, idle])

        return root

    def tick(self):
        self.behaviour_tree.tick()

# --- Custom Behaviours ---

class AnomalyDetected(py_trees.behaviour.Behaviour):
    def __init__(self, name, blackboard):
        super().__init__(name)
        self.blackboard = blackboard

    def update(self):
        if self.blackboard.anomaly_detected:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node, blackboard):
        super().__init__(name)
        self.node = node
        self.blackboard = blackboard
        self.sent_trigger = False

    def initialise(self):
        self.sent_trigger = False
        self.blackboard.gemini_result = None

        # Stop Robot
        stop_msg = Twist()
        self.node.cmd_vel_pub.publish(stop_msg)
        self.node.get_logger().info("[ConsultGemini] Robot Paused.")

        # Trigger Gemini
        self.node.trigger_pub.publish(Empty())
        self.node.get_logger().info("[ConsultGemini] Trigger sent to Gemini.")
        self.sent_trigger = True

    def update(self):
        if self.blackboard.gemini_result:
            self.node.get_logger().info("[ConsultGemini] Result received.")
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node, blackboard):
        super().__init__(name)
        self.node = node
        self.blackboard = blackboard

    def update(self):
        result = self.blackboard.gemini_result
        if not result:
            return py_trees.common.Status.FAILURE

        if result.get('threat_detected'):
            action = result.get('action', 'none')
            threat_type = result.get('type', 'unknown')
            confidence = result.get('confidence', 0.0)

            self.node.get_logger().warn(f"[ExecuteContainment] EXECUTING: {action} for {threat_type} ({confidence})")

            # Reset anomaly state after handling
            self.blackboard.anomaly_detected = False
            return py_trees.common.Status.SUCCESS
        else:
            self.node.get_logger().info("[ExecuteContainment] No threat confirmed. Resuming patrol.")
            self.blackboard.anomaly_detected = False # False alarm
            return py_trees.common.Status.FAILURE # Return failure so we exit Emergency Sequence and go back to Patrol?
            # If we return FAILURE here, the Sequence fails, and Root selector tries next: Patrol. Correct.

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node

    def update(self):
        # Mock Patrol Logic
        # In a real robot, this would send goals to Nav2
        # self.node.get_logger().info("[Patrol] Patrolling...")
        return py_trees.common.Status.RUNNING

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
