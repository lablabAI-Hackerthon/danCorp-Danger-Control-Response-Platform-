import rclpy
from rclpy.node import Node
import py_trees
import time
from std_msgs.msg import String, Bool
import json

class BehaviorTreeNode(Node):
    def __init__(self):
        super().__init__('behavior_tree_node')
        self.get_logger().info('Initializing Behavior Tree...')

        # Publishers
        self.trigger_pub = self.create_publisher(Bool, '/consult_gemini_trigger', 10)

        # Subscribers
        self.result_sub = self.create_subscription(String, '/robot/command', self.result_callback, 10)

        # Blackboard
        self.blackboard = py_trees.blackboard.Blackboard()
        self.blackboard.threat_detected = False
        self.blackboard.result_received = False
        self.blackboard.last_action = None

        self.root = self.create_behavior_tree()
        self.behaviour_tree = py_trees.trees.BehaviourTree(self.root)
        try:
            self.behaviour_tree.setup(timeout=15)
        except RuntimeError as e:
            self.get_logger().error(f"Failed to setup behavior tree: {e}")

        self.timer = self.create_timer(1.0, self.tick) # Tick every second
        self.get_logger().info('Behavior Tree Initialized. Ticking...')

    def result_callback(self, msg):
        try:
            data = json.loads(msg.data)
            self.blackboard.threat_detected = data.get('threat_detected', False)
            self.blackboard.last_action = data.get('action')
            self.blackboard.result_received = True
            self.get_logger().info(f"BT Blackboard Updated: Threat={self.blackboard.threat_detected}")
        except json.JSONDecodeError:
            pass

    def create_behavior_tree(self):
        # Root
        root = py_trees.composites.Selector(name="Root", memory=False)

        # Emergency Sequence
        emergency_seq = py_trees.composites.Sequence(name="Emergency Sequence", memory=True)

        # 1. Check Anomaly (Mock)
        check_anomaly = CheckAnomaly(name="Check Anomaly")

        # 2. Consult Gemini
        consult_gemini = ConsultGemini(name="Consult Gemini", node=self)

        # 3. Execute Containment (Mock - handled by action_controller but BT confirms)
        execute_containment = ExecuteContainment(name="Execute Containment", node=self)

        emergency_seq.add_children([check_anomaly, consult_gemini, execute_containment])

        # Patrol Sequence
        patrol_seq = py_trees.composites.Sequence(name="Patrol Sequence", memory=True)
        patrol_action = Patrol(name="Patrol Waypoints", node=self)
        patrol_seq.add_children([patrol_action])

        # Idle
        idle = py_trees.behaviours.Success(name="Idle")

        root.add_children([emergency_seq, patrol_seq, idle])

        return root

    def tick(self):
        self.behaviour_tree.tick()
        # Visualize tree in logs periodically
        # self.get_logger().info(py_trees.display.ascii_tree(self.root))

class CheckAnomaly(py_trees.behaviour.Behaviour):
    def __init__(self, name):
        super(CheckAnomaly, self).__init__(name)
        self.counter = 0

    def update(self):
        # Mock: Trigger anomaly every 20 ticks
        self.counter += 1
        if self.counter > 20:
             # Reset counter to avoid continuous triggering for this demo logic
             # In real logic, sensor data would drive this
             if self.counter > 25:
                 self.counter = 0
             return py_trees.common.Status.SUCCESS
        return py_trees.common.Status.FAILURE

class ConsultGemini(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ConsultGemini, self).__init__(name)
        self.node = node
        self.blackboard = py_trees.blackboard.Blackboard()

    def initialise(self):
        self.node.get_logger().info("[BT] Triggering Gemini Analysis...")
        self.blackboard.result_received = False
        msg = Bool()
        msg.data = True
        self.node.trigger_pub.publish(msg)

        # Pause robot (Mock)
        # self.node.cmd_vel_pub.publish(Twist())

    def update(self):
        if self.blackboard.result_received:
            if self.blackboard.threat_detected:
                self.node.get_logger().info("[BT] Gemini Confirms Threat!")
                return py_trees.common.Status.SUCCESS
            else:
                self.node.get_logger().info("[BT] Gemini: All Clear.")
                return py_trees.common.Status.FAILURE # Should actually just return FAILURE to stop sequence?
                # If clear, we don't want to execute containment. So FAILURE is correct for Sequence.

        self.node.get_logger().info("[BT] Waiting for Gemini...")
        return py_trees.common.Status.RUNNING

class ExecuteContainment(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(ExecuteContainment, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("[BT] Monitoring Containment Execution...")
        # Since action_controller handles the actual execution based on the topic,
        # we just verify or log here.
        return py_trees.common.Status.SUCCESS

class Patrol(py_trees.behaviour.Behaviour):
    def __init__(self, name, node):
        super(Patrol, self).__init__(name)
        self.node = node

    def update(self):
        self.node.get_logger().info("[BT] Patrolling...")
        # Here we would send Nav2 goals
        return py_trees.common.Status.RUNNING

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
