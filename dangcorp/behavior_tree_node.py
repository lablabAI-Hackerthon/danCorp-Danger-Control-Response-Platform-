import rclpy
from rclpy.node import Node
import py_trees
from std_msgs.msg import String, Bool
import json

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')

        # Blackboard
        self.blackboard = py_trees.blackboard.Client(name="Global")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="gemini_result", access=py_trees.common.Access.WRITE)

        self.blackboard.sensor_trigger = False
        self.blackboard.result_received = False
        self.blackboard.gemini_result = None

        # ROS Interface
        self.publisher_trigger = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        self.sub_command = self.create_subscription(
            String, '/robot/command', self.command_callback, 10)

        # Simulated sensor trigger (for demo purposes, trigger after 10 seconds)
        self.create_timer(10.0, self.simulate_sensor_trigger)

        # Setup Tree
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        self.behaviour_tree.setup(timeout=15)

        self.timer = self.create_timer(0.5, self.tick) # Tick every 0.5s
        self.get_logger().info('Behavior Tree Node Started.')

    def simulate_sensor_trigger(self):
        # Only trigger once for the demo
        if not self.blackboard.sensor_trigger:
            self.get_logger().info("SIMULATION: Sensor Anomaly Detected! (Motion/Gas/Sound)")
            self.blackboard.sensor_trigger = True

    def command_callback(self, msg):
        self.get_logger().info("Received Gemini Result.")
        try:
            data = json.loads(msg.data)
            self.blackboard.gemini_result = data
            self.blackboard.result_received = True
        except json.JSONDecodeError:
            self.get_logger().error("Failed to decode Gemini result.")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # 1. Check Anomaly
        class CheckAnomaly(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super().__init__(name)
                self.blackboard = py_trees.blackboard.Client(name="CheckAnomaly")
                self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

            def update(self):
                if self.blackboard.sensor_trigger:
                    return py_trees.common.Status.SUCCESS
                return py_trees.common.Status.FAILURE

        # 2. Consult Gemini
        class ConsultGemini(py_trees.behaviour.Behaviour):
            def __init__(self, name, node):
                super().__init__(name)
                self.node = node
                self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
                self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
                self.triggered = False

            def initialise(self):
                self.triggered = False
                self.blackboard.result_received = False
                self.node.get_logger().info("Consulting Gemini...")
                msg = Bool()
                msg.data = True
                self.node.publisher_trigger.publish(msg)
                self.triggered = True

            def update(self):
                if self.blackboard.result_received:
                    return py_trees.common.Status.SUCCESS
                return py_trees.common.Status.RUNNING

        # 3. Execute Containment
        class ExecuteContainment(py_trees.behaviour.Behaviour):
            def __init__(self, name, node):
                super().__init__(name)
                self.node = node
                self.blackboard = py_trees.blackboard.Client(name="ExecuteContainment")
                self.blackboard.register_key(key="gemini_result", access=py_trees.common.Access.READ)
                self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

            def update(self):
                result = self.blackboard.gemini_result
                if result and result.get('threat_detected'):
                    self.node.get_logger().warn(f"CONTAINMENT: Executing {result.get('action')}")
                    # Reset sensor trigger to avoid infinite loop
                    self.blackboard.sensor_trigger = False
                    return py_trees.common.Status.SUCCESS
                else:
                    self.node.get_logger().info("No threat confirmed. Resuming patrol.")
                    self.blackboard.sensor_trigger = False # Reset anyway
                    return py_trees.common.Status.FAILURE

        # Construct Tree
        anomaly_node = CheckAnomaly("CheckAnomaly")
        consult_node = ConsultGemini("ConsultGemini", self)
        containment_node = ExecuteContainment("ExecuteContainment", self)

        emergency_seq.add_children([anomaly_node, consult_node, containment_node])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)

        class Patrol(py_trees.behaviour.Behaviour):
            def __init__(self, name, node):
                super().__init__(name)
                self.node = node

            def update(self):
                self.node.get_logger().info("Patrolling...")
                return py_trees.common.Status.RUNNING

        patrol_node = Patrol("Patrol", self)
        patrol_seq.add_children([patrol_node])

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
