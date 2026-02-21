import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import Bool, String
import json

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(CheckAnomaly, self).__init__(name)
        self.node = node

    def update(self):
        if self.node.sensor_triggered:
            self.node.get_logger().info("Anomaly Detected via Sensors!")
            return py_trees.common.Status.SUCCESS
        else:
            return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node

    def initialise(self):
        self.node.result_received = False
        msg = Bool()
        msg.data = True
        self.node.trigger_pub.publish(msg)
        self.node.get_logger().info("Consulting Gemini... Trigger sent.")

    def update(self):
        if self.node.result_received:
            # Check if threat was detected
            try:
                data = json.loads(self.node.latest_result)
                if data.get('threat_detected'):
                    self.node.get_logger().info(f"Threat Confirmed: {data.get('type')}")
                    return py_trees.common.Status.SUCCESS
                else:
                    self.node.get_logger().info("Gemini Analysis: No Threat.")
                    return py_trees.common.Status.FAILURE
            except Exception as e:
                self.node.get_logger().error(f"Error parsing Gemini result: {e}")
                return py_trees.common.Status.FAILURE
        else:
            return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("CONTAINMENT IN PROGRESS... (Action Controller Handling)")
        # In a real scenario, this might monitor the action status
        # Reset sensor trigger after handling to prevent loops?
        # For now, let's just return SUCCESS to complete the sequence.
        # But if we return SUCCESS, the loop restarts. If sensor_triggered is still True, it loops.
        # Ideally, we should reset sensor_trigger here.
        self.node.sensor_triggered = False
        return py_trees.common.Status.SUCCESS

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(Patrol, self).__init__(name)
        self.node = node

    def update(self):
        # self.node.get_logger().info("Patrolling...")
        # Commented out to avoid log spam
        return py_trees.common.Status.RUNNING

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.sensor_triggered = False
        self.result_received = False
        self.latest_result = ""

        # Subscribers
        self.create_subscription(Bool, '/sensor_trigger', self.sensor_callback, 10)
        self.create_subscription(String, '/robot/command', self.command_callback, 10)

        # Publishers
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        self.behaviour_tree.setup(timeout=15)

        self.timer = self.create_timer(0.5, self.tick)
        self.get_logger().info("Behavior Tree Node Initialized.")

    def sensor_callback(self, msg):
        if msg.data:
            self.sensor_triggered = True
            self.get_logger().info("SENSOR TRIGGER RECEIVED")

    def command_callback(self, msg):
        self.latest_result = msg.data
        self.result_received = True
        self.get_logger().info("Received Analysis Result.")

    def create_behavior_tree(self):
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)
        anomaly = CheckAnomaly("Check Anomaly", self)
        consult = ConsultGemini("Consult Gemini", self)
        contain = ExecuteContainment("Execute Containment", self)
        emergency_seq.add_children([anomaly, consult, contain])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol = Patrol("Patrol", self)
        patrol_seq.add_children([patrol])

        root.add_children([emergency_seq, patrol_seq])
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
