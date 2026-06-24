import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_share = get_package_share_directory('dangcorp')
    world_file = os.path.join(pkg_share, 'worlds', 'house.sdf')

    # Gazebo Simulation
    gazebo = ExecuteProcess(
        cmd=['ign', 'gazebo', '-r', world_file],
        output='screen'
    )

    # ROS-GZ Bridge
    # Bridge camera image from Ignition to ROS
    # Bridge cmd_vel from ROS to Ignition
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
            '/cmd_vel@geometry_msgs/msg/Twist@ignition.msgs.Twist'
        ],
        output='screen'
    )

    # Nodes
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

    return LaunchDescription([
        gazebo,
        bridge,
        reasoning_agent,
        action_controller,
        cloud_reporter,
        behavior_tree_node,
    ])
