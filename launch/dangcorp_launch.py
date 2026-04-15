import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, ExecuteProcess
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    # Use empty string since we don't know where the world is exactly in an unbuilt environment
    # In a fully fledged setup we would point this to the correct house.sdf path
    world_file = 'house.sdf'

    return LaunchDescription([
        # Launch Gazebo
        ExecuteProcess(
            cmd=['ign', 'gazebo', world_file, '-r'],
            output='screen'
        ),

        # ROS-Ignition Bridge
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                '/camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
                '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist@ignition.msgs.Twist',
                '/clock@rosgraph_msgs/msg/Clock@ignition.msgs.Clock'
            ],
            output='screen'
        ),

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
