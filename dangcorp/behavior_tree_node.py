import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import py_trees
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", attach_node=None):
        super().__init__(name)
        self.attach_node = attach_node
        self.blackboard = self.attach_blackboard_client(name=self.name)
        self.blackboard.register_key("threat_detected", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key("type", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key("action", access=py_trees.common.Access.WRITE)
        self._result_received = False
        self._start_time = None

    def setup(self, **kwargs):
        if self.attach_node:
            self.subscription = self.attach_node.create_subscription(
                String,
                '/robot/command',
                self.result_callback,
                10)

    def result_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.type = data.get('type', '')
            self.blackboard.action = data.get('action', '')
            self._result_received = True
            if self.attach_node:
                self.attach_node.get_logger().info(f"Gemini result received: {data}")
        except json.JSONDecodeError:
            pass

    def initialise(self):
        self._result_received = False
        if self.attach_node:
            self._start_time = self.attach_node.get_clock().now()
            # In a real system, this might publish a trigger to start processing
            self.attach_node.get_logger().info("Consult_Gemini initialized, waiting for response...")

    def update(self):
        if self._result_received:
            return py_trees.common.Status.SUCCESS

        if self.attach_node and self._start_time:
            current_time = self.attach_node.get_clock().now()
            if (current_time - self._start_time).nanoseconds / 1e9 > 10.0:
                self.attach_node.get_logger().warn("ConsultGemini Timeout!")
                return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')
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

        # Check for anomalies (Mock condition)
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected")

        # Consult Gemini
        consult_gemini = ConsultGemini(name="consult_gemini", attach_node=self)

        # Execute Containment (Mock action)
        execute_containment = py_trees.behaviours.Success(name="execute_containment")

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
