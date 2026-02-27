import rclpy
from rclpy.node import Node
import py_trees
from py_trees.common import Status
from std_msgs.msg import String, Bool
import json
import random

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Blackboard for shared state
        self.blackboard = py_trees.blackboard.Client(name="RobotBlackboard")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        self.blackboard.sensor_trigger = False
        self.blackboard.result_received = False

        # ROS Communication
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        self.result_sub = self.create_subscription(
            String,
            '/robot/command',
            self.result_callback,
            10
        )

        # Build Tree
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(0.5, self.tick)
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def result_callback(self, msg):
        # When we receive a result from Gemini, update the blackboard
        self.get_logger().info("Received analysis result. Updating blackboard.")
        self.blackboard.result_received = True
        try:
            data = json.loads(msg.data)
            # You could store more details if needed
        except:
            pass

    def create_behavior_tree(self):
        # --- Behaviours ---

        # 1. Check Anomaly
        class CheckAnomaly(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super(CheckAnomaly, self).__init__(name)
                self.blackboard = py_trees.blackboard.Client(name="CheckAnomaly")
                self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

            def update(self):
                # In a real system, this checks actual sensors.
                # For this mock, we assume an anomaly is detected if we set the flag manually or randomly.
                if self.blackboard.sensor_trigger:
                    return Status.SUCCESS
                return Status.FAILURE

        # 2. Consult Gemini
        class ConsultGemini(py_trees.behaviour.Behaviour):
            def __init__(self, name, node_ref):
                super(ConsultGemini, self).__init__(name)
                self.node = node_ref
                self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
                self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
                self.triggered = False

            def initialise(self):
                self.triggered = False
                self.blackboard.result_received = False # Reset result flag

            def update(self):
                if not self.triggered:
                    self.node.get_logger().info("Triggering Gemini Consultation...")
                    msg = Bool()
                    msg.data = True
                    self.node.trigger_pub.publish(msg)
                    self.triggered = True
                    return Status.RUNNING

                if self.blackboard.result_received:
                    self.node.get_logger().info("Gemini Result Received. Proceeding.")
                    return Status.SUCCESS

                return Status.RUNNING

        # 3. Execute Containment
        class ExecuteContainment(py_trees.behaviour.Behaviour):
            def __init__(self, name):
                super(ExecuteContainment, self).__init__(name)
                self.blackboard = py_trees.blackboard.Client(name="ExecuteContainment")
                self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

            def update(self):
                # We assume the ActionController has already picked up the /robot/command
                # message published by ReasoningAgent.
                # So here we just confirm completion and reset state.
                self.blackboard.sensor_trigger = False # Reset anomaly trigger
                return Status.SUCCESS

        # --- Tree Structure ---

        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly("Check Anomaly")
        consult_gemini = ConsultGemini("Consult Gemini", self)
        execute_containment = ExecuteContainment("Execute Containment")

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = py_trees.behaviours.Running(name="Patrol Waypoints")
        patrol_seq.add_children([patrol_action])

        # Idle
        idle = py_trees.behaviours.Success(name="Idle")

        root.add_children([emergency_seq, patrol_seq, idle])

        return root

    def tick(self):
        # For demonstration purposes, let's randomly trigger an anomaly
        # if not currently handling one.
        # This makes the simulation "alive".
        if not self.blackboard.sensor_trigger and random.random() < 0.05:
             self.get_logger().warn("SIMULATION: Anomaly Sensor Triggered!")
             self.blackboard.sensor_trigger = True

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
