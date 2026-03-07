import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import ExecuteProcess

def generate_launch_description():
    pkg_share = get_package_share_directory('dangcorp')
    world_path = os.path.join(pkg_share, 'worlds', 'house.sdf')

    return LaunchDescription([
        # Launch Ignition Gazebo with the house world
        ExecuteProcess(
            cmd=['ign', 'gazebo', world_path],
            output='screen'
        ),

        # Bridge
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            name='ros_gz_bridge',
            arguments=[
                '/camera/image_raw@sensor_msgs/msg/Image[ignition.msgs.Image',
                '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist]ignition.msgs.Twist',
                '/clock@rosgraph_msgs/msg/Clock[ignition.msgs.Clock'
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
