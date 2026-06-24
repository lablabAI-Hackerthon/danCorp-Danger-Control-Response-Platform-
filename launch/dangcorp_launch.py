import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')
    # Use ros_gz_sim for Ignition Fortress
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    # Gazebo Sim
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': '-r ' + os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')}.items(),
    )

    # Bridge
    # Bridge Camera and CmdVel
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
            '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist@ignition.msgs.Twist'
        ],
        remappings=[
            ('/model/security_robot/cmd_vel', '/cmd_vel'),
        ],
        output='screen'
    )

    # Dangcorp Nodes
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
