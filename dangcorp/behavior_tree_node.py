import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Empty
import py_trees
import json
import time

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.result_received = False
        self.blackboard = py_trees.blackboard.Blackboard()

    def initialise(self):
        self.node.get_logger().info("ConsultGemini: Triggering Gemini...")
        self.result_received = False

        # Clear previous results
        self.node.latest_gemini_result = None

        # Publish trigger
        msg = Empty()
        self.node.trigger_pub.publish(msg)

        # Reset blackboard threat status
        self.blackboard.threat_detected = False
        self.blackboard.threat_type = None
        self.blackboard.action = None

    def update(self):
        # Check if result received (updated by node callback)
        if self.node.latest_gemini_result:
            data = self.node.latest_gemini_result
            self.node.get_logger().info(f"ConsultGemini: Result received: {data}")

            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.threat_type = data.get('type')
            self.blackboard.action = data.get('action')

            # Clear result so we don't re-use it next time
            self.node.latest_gemini_result = None
            return py_trees.common.Status.SUCCESS

        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(ExecuteContainment, self).__init__(name)
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        if self.blackboard.threat_detected:
            print(f"EXECUTING CONTAINMENT for {self.blackboard.threat_type}: {self.blackboard.action}")
            # The action_controller should have already picked up the command from the topic
            # So this node is mainly for state tracking and logging
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)
        # In a real system, this would subscribe to sensors
        # For now, we mock it or assume it's always checking
        self.has_anomaly = True # Mocking anomaly to force Gemini check for demo

    def update(self):
        if self.has_anomaly:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Publishers and Subscribers
        self.trigger_pub = self.create_publisher(Empty, '/gemini/trigger', 10)
        self.result_sub = self.create_subscription(String, '/robot/command', self.result_callback, 10)

        self.latest_gemini_result = None

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def result_callback(self, msg):
        try:
            self.latest_gemini_result = json.loads(msg.data)
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode Gemini result")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies
        anomaly_detected = CheckAnomaly(name="CheckAnomaly")

        # Consult Gemini
        consult_gemini = ConsultGemini(name="ConsultGemini", node=self)

        # Execute Containment
        execute_containment = ExecuteContainment(name="ExecuteContainment")

        emergency_seq.add_children([anomaly_detected, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        # Mock patrol action
        patrol_action = py_trees.behaviours.Running(name="Patrol Waypoints")
        patrol_seq.add_children([patrol_action])

        # Idle
        idle = py_trees.behaviours.Success(name="Idle")

        root.add_children([emergency_seq, patrol_seq, idle])

        return root

    def tick(self):
        self.behaviour_tree.tick()
        # Visualize tree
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
