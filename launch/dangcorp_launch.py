import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node

def generate_launch_description():
    pkg_dangcorp = get_package_share_directory('dangcorp')
    world_file = os.path.join(pkg_dangcorp, 'worlds', 'house.sdf')

    # Bridge
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/camera@sensor_msgs/msg/Image[ignition.msgs.Image',
            '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist'
        ],
        remappings=[
            ('/camera', '/camera/image_raw')
        ],
        output='screen'
    )

    # Gazebo Sim
    gz_sim = ExecuteProcess(
        cmd=['ign', 'gazebo', '-r', world_file],
        output='screen'
    )

    return LaunchDescription([
        gz_sim,
        bridge,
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
