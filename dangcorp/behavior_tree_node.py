import rclpy
from rclpy.node import Node
import py_trees
import time
import json
from std_msgs.msg import String, Empty

# --- Custom Behavior Classes ---

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name="Patrol"):
        super(Patrol, self).__init__(name)
        self.node = None # Will be set by the tree root or passed in

    def setup(self, **kwargs):
        self.node = kwargs.get('node')

    def update(self):
        if self.node:
            self.node.get_logger().info("Patrolling... (Mocking Nav2)")
        return py_trees.common.Status.RUNNING

class AnomalyDetected(py_trees.behaviour.Behaviour):
    def __init__(self, name="Anomaly Detected?"):
        super(AnomalyDetected, self).__init__(name)
        self.node = None
        self.triggered = False

    def setup(self, **kwargs):
        self.node = kwargs.get('node')

    def update(self):
        # In a real scenario, this would check a sensor topic or a global flag
        # For this MVP, let's pretend we detect something occasionally or via manual trigger
        # We'll check if a 'manual_trigger' flag is set on the node
        if self.node and getattr(self.node, 'manual_anomaly_trigger', False):
            self.node.get_logger().warn("Anomaly Detected!")
            # Reset trigger so we don't loop forever (unless the anomaly persists)
            # For this demo, let's keep it detected until resolved
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult Gemini"):
        super(ConsultGemini, self).__init__(name)
        self.node = None
        self.response_received = False
        self.latest_response = None

    def setup(self, **kwargs):
        self.node = kwargs.get('node')
        # Ensure the node has a publisher for the trigger
        if self.node:
             self.trigger_pub = self.node.create_publisher(Empty, '/gemini/trigger', 10)
             self.result_sub = self.node.create_subscription(String, '/robot/command', self.result_callback, 10)

    def result_callback(self, msg):
        self.latest_response = json.loads(msg.data)
        self.response_received = True

    def initialise(self):
        self.response_received = False
        self.latest_response = None
        if self.node:
            self.node.get_logger().info("Triggering Gemini Reasoning Node...")
            self.trigger_pub.publish(Empty())

    def update(self):
        if self.response_received:
            if self.node:
                self.node.latest_gemini_result = self.latest_response # Store for next node
                self.node.get_logger().info(f"Gemini Decision Received: {self.latest_response.get('action')}")
            return py_trees.common.Status.SUCCESS

        if self.node:
            self.node.get_logger().info("Waiting for Gemini...")
        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name="Execute Containment"):
        super(ExecuteContainment, self).__init__(name)
        self.node = None

    def setup(self, **kwargs):
        self.node = kwargs.get('node')

    def update(self):
        if self.node and hasattr(self.node, 'latest_gemini_result') and self.node.latest_gemini_result:
            action = self.node.latest_gemini_result.get('action', 'Unknown')
            threat_type = self.node.latest_gemini_result.get('type', 'Unknown')

            self.node.get_logger().warn(f"EXECUTING CONTAINMENT: {action} for {threat_type}")

            # Simulate action duration
            # In a real system, this would call an action server

            # Reset anomaly trigger after containment
            self.node.manual_anomaly_trigger = False
            self.node.latest_gemini_result = None

            return py_trees.common.Status.SUCCESS

        return py_trees.common.Status.FAILURE

# --- Main Node ---

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Internal State
        self.manual_anomaly_trigger = False # Can be toggled for testing
        self.latest_gemini_result = None

        # Build Tree
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)

        # Setup with node reference
        try:
            self.behaviour_tree.setup(node=self)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second

        # Helper to trigger anomaly manually (for testing)
        self.create_subscription(Empty, '/test/anomaly', self.anomaly_cb, 10)

        self.get_logger().info('Behavior Tree Initialized. Waiting for events...')

    def anomaly_cb(self, msg):
        self.get_logger().warn("Manual Anomaly Trigger Received!")
        self.manual_anomaly_trigger = True

    def create_behavior_tree(self):
        # Root Selector (Priorities)
        root = py_trees.composites.Selector(name="Root", memory=False)

        # 1. Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Response", memory=True)

        anomaly_detected = AnomalyDetected()
        consult_gemini = ConsultGemini()
        execute_containment = ExecuteContainment()

        emergency_seq.add_children([anomaly_detected, consult_gemini, execute_containment])

        # 2. Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Routine", memory=True)
        patrol_action = Patrol()
        patrol_seq.add_children([patrol_action])

        # 3. Idle (Fallback)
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
