from launch import LaunchDescription
from launch.actions import ExecuteProcess
from launch_ros.actions import Node

def generate_launch_description():
    return LaunchDescription([
        # Launch Gazebo Simulation
        ExecuteProcess(
            cmd=['ign', 'gazebo', 'worlds/house.sdf', '-r'],
            output='screen'
        ),

        # ROS-Ignition Bridge
        Node(
            package='ros_gz_bridge',
            executable='parameter_bridge',
            arguments=[
                '/camera/image_raw@sensor_msgs/msg/Image@gz.msgs.Image',
                '/model/security_robot/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
                '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock'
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
