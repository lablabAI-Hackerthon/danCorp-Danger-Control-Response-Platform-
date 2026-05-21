import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import String, Bool
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", node=None):
        super().__init__(name)
        self.node = node

    def setup(self, **kwargs):
        pass

    def initialise(self):
        self.logger.debug("  %s [ConsultGemini::initialise()]" % self.name)
        # Reset result_received blackboard key
        py_trees.blackboard.Blackboard().set("result_received", False)

        # Trigger Gemini
        msg = Bool()
        msg.data = True
        self.node.trigger_publisher.publish(msg)

        # Start timeout timer
        self.start_time = self.node.get_clock().now()

    def update(self):
        self.logger.debug("  %s [ConsultGemini::update()]" % self.name)

        # Check if result is received
        result_received = py_trees.blackboard.Blackboard().get("result_received")
        if result_received:
             return py_trees.common.Status.SUCCESS

        # Check timeout
        current_time = self.node.get_clock().now()
        time_diff = (current_time.nanoseconds - self.start_time.nanoseconds) / 1e9
        if time_diff > 10.0:
            self.node.get_logger().error("Consult Gemini timed out.")
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        self.logger.debug("  %s [ConsultGemini::terminate().terminate()][%s->%s]" % (self.name, self.status, new_status))


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.trigger_publisher = self.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.command_subscription = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        py_trees.blackboard.Blackboard().set("result_received", False)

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
             json.loads(msg.data)
             py_trees.blackboard.Blackboard().set("result_received", True)
        except json.JSONDecodeError:
            pass

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", node=self)

        emergency_seq.add_children([anomaly_detected, consult_gemini])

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
