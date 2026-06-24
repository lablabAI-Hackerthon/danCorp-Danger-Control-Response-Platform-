import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')
    world_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    # Bridge configuration
    # Camera: Ignition -> ROS (Image)
    # Cmd Vel: ROS -> Ignition (Twist)
    # Clock: Ignition -> ROS (Clock)
    bridge_config = [
        '/camera/image_raw@sensor_msgs/msg/Image[ignition.msgs.Image',
        '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist',
        '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock'
    ]

    # ros_gz_bridge parameter_bridge expects arguments as a list of topic strings
    # We join them into a list of separate arguments if using 'arguments=[arg1, arg2]'
    # Or we can just pass them individually.
    # The 'parameter_bridge' executable takes topic mapping as args.

    return LaunchDescription([
        # Launch Gazebo
        ExecuteProcess(
            cmd=['ign', 'gazebo', '-r', world_file],
            output='screen'
        ),

        # ROS Gz Bridge
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=bridge_config,
            output='screen'
        ),

        # Dangcorp Nodes
        Node(
            package='dangcorp',
            executable='reasoning_agent',
            name='reasoning_agent',
            output='screen'
        ),
        Node(
            package='dangcorp',
            executable='action_controller',
            name='action_controller',
            output='screen'
        ),
        Node(
            package='dangcorp',
            executable='cloud_reporter',
            name='cloud_reporter',
            output='screen'
        ),
        Node(
            package='dangcorp',
            executable='behavior_tree_node',
            name='behavior_tree_node',
            output='screen'
        ),
    ])
