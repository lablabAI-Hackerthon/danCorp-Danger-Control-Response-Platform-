import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')
    world_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    # Launch Gazebo Sim
    # We use ros_gz_sim pkg which provides gz_sim.launch.py
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_file}'}.items(),
    )

    # ROS-GZ Bridge
    # Bridges:
    # /camera/image_raw (Ignition -> ROS)
    # /model/security_robot/cmd_vel (ROS -> Ignition)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
            '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist@ignition.msgs.Twist'
        ],
        output='screen'
    )

    # Reasoning Agent
    reasoning_node = Node(
        package='dangcorp',
        executable='reasoning_agent',
        name='reasoning_agent',
        output='screen'
    )

    # Action Controller
    action_node = Node(
        package='dangcorp',
        executable='action_controller',
        name='action_controller',
        output='screen'
    )

    # Cloud Reporter
    reporter_node = Node(
        package='dangcorp',
        executable='cloud_reporter',
        name='cloud_reporter',
        output='screen'
    )

    # Behavior Tree
    bt_node = Node(
        package='dangcorp',
        executable='behavior_tree_node',
        name='behavior_tree_node',
        output='screen'
    )

    return LaunchDescription([
        gz_sim,
        bridge,
        reasoning_node,
        action_node,
        reporter_node,
        bt_node
    ])
