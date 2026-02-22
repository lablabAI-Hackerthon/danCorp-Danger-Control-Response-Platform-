import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')

    # Check if ros_gz_sim is available, otherwise might be ros_ign_gazebo
    try:
        pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')
        gz_sim_pkg_name = 'ros_gz_sim'
    except:
        try:
            pkg_ros_gz_sim = get_package_share_directory('ros_ign_gazebo')
            gz_sim_pkg_name = 'ros_ign_gazebo'
        except:
            # Fallback for testing environment where gz might not be installed
            print("Gazebo packages not found. Skipping simulation launch.")
            pkg_ros_gz_sim = None

    # Simulation world
    world_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    launch_actions = []

    if pkg_ros_gz_sim:
        # Bridge configuration
        bridge = Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                '/cmd_vel@geometry_msgs/msg/Twist@ignition.msgs.Twist',
                '/camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
                '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock'
            ],
            output='screen'
        )
        launch_actions.append(bridge)

        # Gazebo Sim
        # Note: gz_args needs to specify the world file
        gazebo = IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
            ),
            launch_arguments={'gz_args': f'-r {world_file}'}.items(),
        )
        launch_actions.append(gazebo)

    launch_actions.extend([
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

    return LaunchDescription(launch_actions)
