import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, attach_node):
        super(ConsultGemini, self).__init__(name)
        self.attach_node = attach_node
        self.blackboard = py_trees.blackboard.Client(name=self.name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        self.trigger_pub = self.attach_node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.trigger_sent = False
        self.start_time = None

    def setup(self, **kwargs):
        self.logger.debug(f"{self.name}.setup()")

    def initialise(self):
        self.logger.debug(f"{self.name}.initialise()")
        self.trigger_sent = False
        self.start_time = self.attach_node.get_clock().now()

    def update(self):
        self.logger.debug(f"{self.name}.update()")

        if not self.trigger_sent:
            msg = Bool()
            msg.data = True
            self.trigger_pub.publish(msg)
            self.trigger_sent = True
            self.attach_node.get_logger().info('Sent trigger to Gemini Agent')
            return py_trees.common.Status.RUNNING

        if self.blackboard.exists("result_received"):
            self.attach_node.get_logger().info('Received result from Gemini')
            # Unset before returning success to avoid infinite success loop on next tick
            self.blackboard.unset("result_received")
            return py_trees.common.Status.SUCCESS

        current_time = self.attach_node.get_clock().now()
        time_diff = current_time - self.start_time
        if time_diff.nanoseconds / 1e9 > 10.0:
            self.attach_node.get_logger().warn('Timeout waiting for Gemini result')
            return py_trees.common.Status.FAILURE

        return py_trees.common.Status.RUNNING

    def terminate(self, new_status):
        self.logger.debug(f"{self.name}.terminate({new_status})")

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')

        self.blackboard = py_trees.blackboard.Client(name="CommandListener")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)
        self.get_logger().info('Initializing Behavior Tree...')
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
            # Just receiving a valid parseable JSON is enough to unblock the tree
            self.blackboard.result_received = True
            self.get_logger().info('Command callback set blackboard result_received flag')
        except json.JSONDecodeError:
            self.get_logger().error('Failed to parse command JSON')

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition - always false for now unless we hook up a subscriber)
        anomaly_detected = py_trees.behaviours.Success(name="Anomaly Detected?") # Placeholder

        # Consult Gemini
        consult_gemini = ConsultGemini(name="Consult_Gemini", attach_node=self)

        # Execute Containment (Mock action)
        execute_containment = py_trees.behaviours.Success(name="Execute_Containment") # Placeholder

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
