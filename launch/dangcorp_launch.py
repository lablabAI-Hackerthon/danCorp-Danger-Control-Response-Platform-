import os

from ament_index_python.packages import get_package_share_directory

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    # Core Application Nodes
    reasoning_agent = Node(
        package='dangcorp',
        executable='reasoning_agent',
        name='reasoning_agent',
        output='screen'
    )

    action_controller = Node(
        package='dangcorp',
        executable='action_controller',
        name='action_controller',
        output='screen'
    )

    cloud_reporter = Node(
        package='dangcorp',
        executable='cloud_reporter',
        name='cloud_reporter',
        output='screen'
    )

    behavior_tree_node = Node(
        package='dangcorp',
        executable='behavior_tree_node',
        name='behavior_tree_node',
        output='screen'
    )

    # Bridge configuration
    bridge_node = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera/image_raw@sensor_msgs/msg/Image[ignition.msgs.Image',
            '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist',
            '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock',
        ],
        output='screen'
    )

    return LaunchDescription([
        reasoning_agent,
        action_controller,
        cloud_reporter,
        behavior_tree_node,
        bridge_node
    ])
