import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.sensor_trigger = False

        # Subscriber to sensor trigger
        self.node.create_subscription(Bool, '/sensor_trigger', self.sensor_callback, 10)

    def sensor_callback(self, msg):
        if msg.data:
            self.node.get_logger().info(f"[{self.name}] Anomaly sensor triggered!")
            self.blackboard.sensor_trigger = True

    def update(self):
        if self.blackboard.sensor_trigger:
            return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()
        self.publisher = self.node.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.triggered = False

        # Subscribe to robot command to know when result is ready
        self.node.create_subscription(String, '/robot/command', self.command_callback, 10)

    def command_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.result_received = True
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.threat_data = data
            self.node.get_logger().info(f"[{self.name}] Result received: Threat={self.blackboard.threat_detected}")
        except json.JSONDecodeError:
            pass

    def initialise(self):
        self.node.get_logger().info(f"[{self.name}] Triggering Gemini...")
        self.publisher.publish(Bool(data=True))
        self.blackboard.result_received = False
        self.triggered = True

    def update(self):
        if self.blackboard.result_received:
            if self.blackboard.threat_detected:
                return py_trees.common.Status.SUCCESS
            else:
                # If no threat, we probably want to go back to Idle/Patrol.
                # Returning FAILURE here means the Sequence (Emergency Sequence) fails,
                # so the Selector goes to the next child (Patrol).
                # Reset sensor trigger so we don't loop immediately (unless sensor is still firing)
                self.blackboard.sensor_trigger = False
                return py_trees.common.Status.FAILURE
        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def update(self):
        self.node.get_logger().info(f"[{self.name}] Containment Executed (via ActionController).")
        # Reset trigger so we can detect again later
        self.blackboard.sensor_trigger = False
        return py_trees.common.Status.SUCCESS

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super().__init__(name)
        self.node = node

    def update(self):
        # In a real scenario, this would send navigation goals
        # self.node.get_logger().info(f"[{self.name}] Patrolling...")
        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        self.behaviour_tree.setup(timeout=15)

        self.timer = self.create_timer(0.5, self.tick)
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def create_behavior_tree(self):
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly("CheckAnomaly", self)
        consult_gemini = ConsultGemini("ConsultGemini", self)
        execute_containment = ExecuteContainment("ExecuteContainment", self)

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol = Patrol("Patrol", self)
        patrol_seq.add_children([patrol])

        # Idle (fallback)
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
