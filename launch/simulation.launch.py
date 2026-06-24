import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')
    world_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    return LaunchDescription([
        # Launch Gazebo (Ignition) with the world file
        # Using 'ign gazebo' directly as a subprocess
        ExecuteProcess(
            cmd=['ign', 'gazebo', '-r', world_file],
            output='screen'
        ),

        # Reasoning Node (Gemini)
        Node(
            package='dangcorp',
            executable='reasoning_agent',
            name='reasoning_agent',
            output='screen',
            parameters=[{'use_sim_time': True}]
        ),

        # Behavior Tree Node
        Node(
            package='dangcorp',
            executable='behavior_tree_node',
            name='behavior_tree_node',
            output='screen',
            parameters=[{'use_sim_time': True}]
        ),

        # Action Controller (Simple mockup)
        Node(
            package='dangcorp',
            executable='action_controller',
            name='action_controller',
            output='screen',
            parameters=[{'use_sim_time': True}]
        ),
    ])
