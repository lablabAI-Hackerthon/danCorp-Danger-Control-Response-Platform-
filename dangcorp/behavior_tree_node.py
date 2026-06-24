import rclpy
from rclpy.node import Node
import py_trees
from py_trees.common import Status
from std_msgs.msg import Empty, String
import json
import time

# Blackboard keys
BLACKBOARD_THREAT_DETECTED = "threat_detected"
BLACKBOARD_RESULT_RECEIVED = "result_received"

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.publisher = self.node.create_publisher(Empty, '/gemini/trigger', 10)
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key=BLACKBOARD_RESULT_RECEIVED, access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key=BLACKBOARD_THREAT_DETECTED, access=py_trees.common.Access.READ)

    def initialise(self):
        self.node.get_logger().info(f"[{self.name}] Triggering Gemini...")
        self.blackboard.result_received = False
        msg = Empty()
        self.publisher.publish(msg)

    def update(self):
        # Check if result received
        if self.blackboard.exists(BLACKBOARD_RESULT_RECEIVED) and self.blackboard.result_received:
            if self.blackboard.threat_detected:
                self.node.get_logger().info(f"[{self.name}] Threat confirmed!")
                return Status.SUCCESS
            else:
                self.node.get_logger().info(f"[{self.name}] No threat detected.")
                return Status.FAILURE

        return Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info(f"[{self.name}] Monitoring containment actions...")
        # In reality, this might wait for feedback from ActionController
        return Status.SUCCESS

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard
        self.blackboard = py_trees.blackboard.Client(name="Global")
        self.blackboard.register_key(key=BLACKBOARD_THREAT_DETECTED, access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key=BLACKBOARD_RESULT_RECEIVED, access=py_trees.common.Access.WRITE)
        self.blackboard.threat_detected = False
        self.blackboard.result_received = False

        # Subscription for Gemini Results (via Robot Command for now)
        self.create_subscription(String, '/robot/command', self.command_callback, 10)

        # Build Tree
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(0.1, self.tick) # Fast tick
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.result_received = True
            self.get_logger().info(f"BT Blackboard Updated: Threat={self.blackboard.threat_detected}")
        except json.JSONDecodeError:
            pass

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # 1. Anomaly Detected? (Mock condition - assume True for demo if we want to force flow,
        # or implement a real check. For MVP, let's make it check a topic or just succeed periodically)
        # Let's make it always Success for "Patrol -> Detect" flow simulation,
        # or better: "Idle" -> "Patrol". If "Patrol" sees something, it returns Failure?
        # Usually: Selector(Emergency, Patrol, Idle).
        # If Emergency succeeds, we are handling emergency.
        # Emergency starts with "Is Anomaly Detected?".
        # We can simulate this by a random chance or a flag.
        # For the hackathon demo, we want it to trigger.
        # Let's assume we have an "Anomaly" flag we can toggle, or just always check Gemini.
        # Let's make "Anomaly Detected?" always SUCCESS for this "Simulation-First" where we want to test Gemini.
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected? (Simulated)")

        # 2. Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        # 3. Execute Containment (Only runs if Consult Gemini returns SUCCESS i.e. Threat Detected)
        execute_containment = ExecuteContainment(name="Execute_Containment", node=self)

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

        # Reset result_received after a tick if it was consumed?
        # No, ConsultGemini needs it.
        # But if we loop, we need to reset it.
        # Ideally, 'ConsultGemini' should clear it on initialise().
        # But 'ConsultGemini' behavior doesn't have write access easily unless registered.
        # Let's clear it here if the tree finished with Success/Failure.
        pass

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
