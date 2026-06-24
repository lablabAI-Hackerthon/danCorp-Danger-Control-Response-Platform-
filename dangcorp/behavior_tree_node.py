import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
import json
import time

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard
        self.blackboard = py_trees.blackboard.Client(name="Global")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="threat_confirmed", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="latest_command", access=py_trees.common.Access.WRITE)

        self.blackboard.sensor_trigger = False
        self.blackboard.result_received = False
        self.blackboard.threat_confirmed = False

        # Publishers/Subscribers
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)
        self.command_sub = self.create_subscription(String, '/robot/command', self.command_callback, 10)
        self.sensor_sub = self.create_subscription(Bool, '/mock_sensor_trigger', self.sensor_callback, 10)

        # Setup Tree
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
            self.blackboard.result_received = True
            self.blackboard.latest_command = data
            if data.get('threat_detected'):
                self.blackboard.threat_confirmed = True
            else:
                self.blackboard.threat_confirmed = False
        except json.JSONDecodeError:
            pass

    def sensor_callback(self, msg):
        self.blackboard.sensor_trigger = msg.data
        if msg.data:
            self.get_logger().info("Anomaly Detected via Sensor! Triggering Emergency Sequence.")

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # 1. Check Anomaly
        class CheckAnomaly(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super(CheckAnomaly, self).__init__(name)
                self.blackboard = py_trees.blackboard.Client(name="CheckAnomaly")
                self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

            def update(self):
                if self.blackboard.sensor_trigger:
                    return py_trees.common.Status.SUCCESS
                return py_trees.common.Status.FAILURE

        check_anomaly = CheckAnomaly("CheckAnomaly")

        # 2. Consult Gemini
        class ConsultGemini(py_trees.behaviour.Behaviour):
            def __init__(self, name, node):
                super(ConsultGemini, self).__init__(name)
                self.node = node
                self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
                self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
                self.blackboard.register_key(key="result_received", access=py_trees.common.Access.READ)

            def initialise(self):
                self.blackboard.result_received = False
                msg = Bool()
                msg.data = True
                self.node.trigger_pub.publish(msg)
                self.node.get_logger().info("ConsultGemini: Trigger sent.")

            def update(self):
                if self.blackboard.result_received:
                    return py_trees.common.Status.SUCCESS
                return py_trees.common.Status.RUNNING

        consult_gemini = ConsultGemini("Consult_Gemini", self)

        # 3. Execute Containment
        class ExecuteContainment(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super(ExecuteContainment, self).__init__(name)
                self.blackboard = py_trees.blackboard.Client(name="ExecuteContainment")
                self.blackboard.register_key(key="threat_confirmed", access=py_trees.common.Access.READ)
                self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

            def update(self):
                # Always reset sensor trigger once we've reached this stage
                # because we have consulted Gemini and got a result.
                self.blackboard.sensor_trigger = False

                if self.blackboard.threat_confirmed:
                    return py_trees.common.Status.SUCCESS
                else:
                    # No threat, so we successfully handled the "false alarm"
                    return py_trees.common.Status.SUCCESS

        execute_containment = ExecuteContainment("Execute_Containment")

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)

        class Patrol(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super(Patrol, self).__init__(name)
            def update(self):
                # self.logger.info("Patrolling...")
                return py_trees.common.Status.RUNNING

        patrol_action = Patrol("Patrol Waypoints")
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
