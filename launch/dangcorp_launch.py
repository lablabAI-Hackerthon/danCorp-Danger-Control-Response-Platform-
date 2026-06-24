import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, ExecuteProcess
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    pkg_share = get_package_share_directory('dangcorp')
    world_file = os.path.join(pkg_share, 'worlds', 'house.sdf')

    # Gazebo Sim
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_file}'}.items(),
    )

    # Bridge
    # /camera/image_raw (Ignition) -> /camera/image_raw (ROS)
    # /model/security_robot/cmd_vel (ROS) -> /model/security_robot/cmd_vel (Ignition)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera/image_raw@sensor_msgs/msg/Image@ignition.msgs.Image',
            '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist@ignition.msgs.Twist'
        ],
        output='screen'
    )

    # Custom Nodes
    behavior_tree = Node(
        package='dangcorp',
        executable='behavior_tree_node',
        name='behavior_tree_node',
        output='screen'
    )

    reasoning_agent = Node(
        package='dangcorp',
        executable='reasoning_agent',
        name='reasoning_agent',
        output='screen',
        parameters=[{'google_api_key': LaunchConfiguration('google_api_key')}]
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

    return LaunchDescription([
        DeclareLaunchArgument(
            'google_api_key',
            default_value='',
            description='Google Gemini API Key'
        ),
        gazebo,
        bridge,
        behavior_tree,
        reasoning_agent,
        action_controller,
        cloud_reporter
    ])
