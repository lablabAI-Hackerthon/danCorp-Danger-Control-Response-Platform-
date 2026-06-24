from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

def generate_launch_description():
    pkg_ros_gz_sim = FindPackageShare('ros_gz_sim')
    pkg_dangcorp = FindPackageShare('dangcorp')

    # Arguments
    world_arg = DeclareLaunchArgument(
        'world',
        default_value='house.sdf',
        description='World to load into Gazebo'
    )

    # Gazebo Sim
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            PathJoinSubstitution([pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py'])
        ),
        launch_arguments={
            'gz_args': PathJoinSubstitution([pkg_dangcorp, 'worlds', LaunchConfiguration('world')])
        }.items(),
    )

    # Bridge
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

    # Dangcorp Nodes
    reasoning_agent = Node(
        package='dangcorp',
        executable='reasoning_agent',
        name='reasoning_agent',
        output='screen',
        parameters=[{'google_api_key': ''}] # Or fetch from env here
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
        world_arg,
        gz_sim,
        bridge,
        reasoning_agent,
        action_controller,
        cloud_reporter,
        behavior_tree_node
    ])
