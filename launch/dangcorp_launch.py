import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    sdf_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    return LaunchDescription([
        # Gazebo Sim
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
            ),
            launch_arguments={'gz_args': f'-r {sdf_file}'}.items(),
        ),

        # Bridge
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                '/camera/image_raw@sensor_msgs/msg/Image]ignition.msgs.Image',
                '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist[ignition.msgs.Twist',
                '/clock@rosgraph_msgs/msg/Clock]ignition.msgs.Clock'
            ],
            output='screen'
        ),

        # Nodes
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
