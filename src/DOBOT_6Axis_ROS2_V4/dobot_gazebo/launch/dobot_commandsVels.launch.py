import os
import xacro
import yaml

from launch import LaunchDescription
from launch.actions import ExecuteProcess, RegisterEventHandler
from launch.event_handlers import OnProcessExit
from launch_ros.actions import Node
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.actions import IncludeLaunchDescription
from ament_index_python.packages import get_package_share_directory


def load_file(package_name, file_path):
    pkg_path = get_package_share_directory(package_name)
    abs_path = os.path.join(pkg_path, file_path)
    with open(abs_path, 'r') as f:
        return f.read()


def load_yaml(package_name, file_path):
    pkg_path = get_package_share_directory(package_name)
    abs_path = os.path.join(pkg_path, file_path)
    with open(abs_path, 'r') as f:
        return yaml.safe_load(f)


def generate_launch_description():
    package_name = 'cra_description'
    moveit_pkg = 'cr5_moveit'
    robot_name = 'cr5_robot'

    xacro_path = os.path.join(
        get_package_share_directory(package_name),
        'urdf',
        'cr5_robotInertiaOk.xacro'
    )
    doc = xacro.process_file(xacro_path)
    robot_description = {'robot_description': doc.toxml()}

    controllers_yaml = load_yaml(moveit_pkg, 'config/ros2_controllers_velocity.yaml')

    robot_state_pub = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        output='screen',
        parameters=[robot_description]
    )

    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(get_package_share_directory('gazebo_ros'), 'launch', 'gazebo.launch.py')
        ])
    )

    spawn_robot = Node(
        package='gazebo_ros',
        executable='spawn_entity.py',
        arguments=['-topic', 'robot_description', '-entity', robot_name],
        output='screen'
    )

    control_node = Node(
        package='controller_manager',
        executable='ros2_control_node',
        parameters=[robot_description, controllers_yaml],
        output='screen'
    )

    spawn_joint_state_broadcaster = ExecuteProcess(
        cmd=['ros2', 'control', 'load_controller', '--set-state', 'active', 'joint_state_broadcaster'],
        output='screen'
    )

    spawn_velocity_controller = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['cr5_velocity_controller', '--controller-type', 'velocity_controllers/JointGroupVelocityController', '--param-file', os.path.join(get_package_share_directory('cr5_moveit'), 'config/ros2_controllers_velocity.yaml')],
        output='screen'
    )


    return LaunchDescription([
        gazebo,
        robot_state_pub,
        spawn_robot,
        control_node,
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=spawn_robot,
                on_exit=[spawn_joint_state_broadcaster]
            )
        ),
        RegisterEventHandler(
            event_handler=OnProcessExit(
                target_action=spawn_joint_state_broadcaster,
                on_exit=[spawn_velocity_controller]
            )
        )
    ])
