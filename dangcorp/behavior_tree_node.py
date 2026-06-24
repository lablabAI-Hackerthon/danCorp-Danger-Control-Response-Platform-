import rclpy
from rclpy.node import Node
from std_msgs.msg import String, Bool
import py_trees
from py_trees.behaviour import Behaviour
from py_trees.common import Status
import json

# --- Custom Behaviors ---

class CheckAnomaly(Behaviour):
    def __init__(self, name="Check Anomaly"):
        super(CheckAnomaly, self).__init__(name)
        self.blackboard = py_trees.blackboard.Client(name="CheckAnomaly")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.READ)

    def update(self):
        # Check if sensor_trigger is set to True
        try:
            triggered = self.blackboard.sensor_trigger
            if triggered:
                return Status.SUCCESS
        except AttributeError:
            pass # Key might not exist yet
        except KeyError:
             pass

        return Status.FAILURE

class ConsultGemini(Behaviour):
    def __init__(self, node, name="Consult Gemini"):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ConsultGemini")
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)
        # We also need to know if we already triggered it to avoid re-triggering
        self.triggered = False

    def initialise(self):
        self.triggered = False
        self.blackboard.result_received = False
        # Publish trigger
        msg = Bool()
        msg.data = True
        self.node.trigger_pub.publish(msg)
        self.node.get_logger().info("[BT] Consulting Gemini: Trigger sent.")
        self.triggered = True

    def update(self):
        # Wait for result
        if self.blackboard.result_received:
            self.node.get_logger().info("[BT] Result received from Gemini.")
            return Status.SUCCESS

        return Status.RUNNING

class ExecuteContainment(Behaviour):
    def __init__(self, node, name="Execute Containment"):
        super(ExecuteContainment, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Client(name="ExecuteContainment")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)

    def update(self):
        self.node.get_logger().info("[BT] Executing Containment Protocol.")
        # Reset the trigger so we don't loop infinitely
        self.blackboard.sensor_trigger = False
        return Status.SUCCESS

class Patrol(Behaviour):
    def __init__(self, node, name="Patrol"):
        super(Patrol, self).__init__(name)
        self.node = node

    def update(self):
        # self.node.get_logger().info("[BT] Patrolling...") # Too noisy
        return Status.RUNNING

# --- ROS Node ---

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Publishers
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        # Subscribers
        self.command_sub = self.create_subscription(
            String,
            '/robot/command',
            self.command_callback,
            10
        )
        # Mock Sensor Trigger (for testing/demo)
        self.sensor_sub = self.create_subscription(
            Bool,
            '/simulated_sensor_trigger',
            self.sensor_callback,
            10
        )

        # Blackboard Setup
        self.blackboard = py_trees.blackboard.Client(name="Root")
        self.blackboard.register_key(key="sensor_trigger", access=py_trees.common.Access.WRITE)
        self.blackboard.register_key(key="result_received", access=py_trees.common.Access.WRITE)

        # Initialize Blackboard keys
        self.blackboard.sensor_trigger = False
        self.blackboard.result_received = False

        # Build Tree
        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        self.behaviour_tree.setup(timeout=15)

        self.timer = self.create_timer(0.5, self.tick) # Tick every 0.5s
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def create_behavior_tree(self):
        # Root Selector
        root = py_trees.composites.Selector(name="Root", memory=False)

        # 1. Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        check_anomaly = CheckAnomaly(name="Anomaly Detected?")
        consult_gemini = ConsultGemini(self, name="Consult_Gemini")
        execute_containment = ExecuteContainment(self, name="Execute_Containment")

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # 2. Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = Patrol(self, name="Patrol Waypoints")
        patrol_seq.add_children([patrol_action])

        # 3. Idle
        idle = py_trees.behaviours.Success(name="Idle")

        root.add_children([emergency_seq, patrol_seq, idle])

        return root

    def tick(self):
        self.behaviour_tree.tick()

    def command_callback(self, msg):
        # When we receive a command from Reasoning Agent, it means analysis is done
        self.blackboard.result_received = True

    def sensor_callback(self, msg):
        if msg.data:
            self.get_logger().info("!!! SENSOR TRIGGER RECEIVED !!!")
            self.blackboard.sensor_trigger = True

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
