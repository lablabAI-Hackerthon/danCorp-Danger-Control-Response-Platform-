import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name="Consult_Gemini", node=None):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name=name)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)

        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.timeout = 10.0 # 10 seconds
        self.start_time = None

    def update(self):
        # Initial call
        if self.status == py_trees.common.Status.INVALID:
            self.node.get_logger().info("ConsultGemini: Sending trigger to ReasoningAgent")
            msg = Bool()
            msg.data = True
            self.publisher.publish(msg)
            self.start_time = self.node.get_clock().now()
            return py_trees.common.Status.RUNNING

        # Check for timeout
        current_time = self.node.get_clock().now()
        if (current_time - self.start_time).nanoseconds > self.timeout * 1e9:
            self.node.get_logger().warn("ConsultGemini: Timeout waiting for response")
            return py_trees.common.Status.FAILURE

        # Wait for result to be populated by the subscriber in the main node
        if self.blackboard.exists("result_received") and self.blackboard.result_received:
            self.node.get_logger().info("ConsultGemini: Received result from ReasoningAgent")
            self.blackboard.unset("result_received") # Reset for next time
            return py_trees.common.Status.SUCCESS

        return py_trees.common.Status.RUNNING


class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Subscriber to know when ReasoningAgent has responded
        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10)

        self.blackboard = py_trees.blackboard.Client(name="BT_Node")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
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
        # Received a command from Reasoning Agent, update blackboard
        self.blackboard.result_received = True

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # Check for anomalies (Mock condition)
        anomaly_detected = py_trees.behaviours.Success(name="anomaly_detected")

        # Consult Gemini
        consult_gemini = ConsultGemini(name="consult_gemini", node=self)

        # Execute Containment (Placeholder for the rest of the sequence)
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
