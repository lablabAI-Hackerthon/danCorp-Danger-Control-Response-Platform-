import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import String, Bool
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", node=None):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.result_received = False

        self.trigger_pub = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.start_time = None
        self.timeout = 10.0

    def setup(self):
        self.logger.debug("  %s [ConsultGemini::setup()]" % self.name)

    def initialise(self):
        self.logger.debug("  %s [ConsultGemini::initialise()]" % self.name)
        self.blackboard.result_received = False
        trigger_msg = Bool()
        trigger_msg.data = True
        self.trigger_pub.publish(trigger_msg)
        self.start_time = self.node.get_clock().now()

    def update(self):
        self.logger.debug("  %s [ConsultGemini::update()]" % self.name)

        if self.blackboard.result_received:
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        current_time = self.node.get_clock().now()
        time_elapsed = (current_time - self.start_time).nanoseconds / 1e9

        if time_elapsed > self.timeout:
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        self.logger.debug("  %s [ConsultGemini::terminate().terminate()][%s->%s]" % (self.name, self.status, new_status))


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.blackboard = py_trees.blackboard.Client(name="BehaviorTreeNode")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="threat_detected", access=py_trees.common.Access.WRITE)
        self.blackboard.result_received = False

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
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.result_received = True
        except Exception as e:
            self.get_logger().error(f"Failed to parse command: {e}")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected") # Placeholder

        # Consult Gemini
        consult_gemini = ConsultGemini(name="consult_gemini", node=self)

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
