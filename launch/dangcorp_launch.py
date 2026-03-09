import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node

def generate_launch_description():
    # Get the package directory
    pkg_dangcorp = get_package_share_directory('dangcorp')

    # Path to the SDF world
    world_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    # Launch Gazebo Ignition
    gazebo = ExecuteProcess(
        cmd=['ign', 'gazebo', world_file, '-r'],
        output='screen'
    )

    # ROS-GZ Bridge
    # Bridging topics:
    # 1. /camera/image_raw (Ignition to ROS)
    # 2. /model/security_robot/cmd_vel (ROS to Ignition)
    # 3. /clock (Ignition to ROS)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera/image_raw@sensor_msgs/msg/Image[ignition.msgs.Image',
            '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist',
            '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock'
        ],
        output='screen'
    )

    return LaunchDescription([
        gazebo,
        bridge,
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
