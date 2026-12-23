"""Show the vehicle in RViz with sliders for steering and wheels."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    share = get_package_share_directory("test_bench_vehicle_description")
    with open(os.path.join(share, "urdf", "test_bench_vehicle.urdf"), encoding="utf-8") as f:
        vehicle = f.read()
    return LaunchDescription([
        Node(package="robot_state_publisher", executable="robot_state_publisher", parameters=[{"robot_description": vehicle}]),
        # the sliders use their own small URDF, so they only show the servo and rear axle
        Node(package="joint_state_publisher_gui", executable="joint_state_publisher_gui",
             arguments=[os.path.join(share, "urdf", "controls.urdf")],
             remappings=[("joint_states", "actuator_states"), ("robot_description", "actuator_description")]),
        Node(package="test_bench_vehicle_description", executable="vehicle_joints.py"),
        Node(package="rviz2", executable="rviz2", arguments=["-d", os.path.join(share, "rviz", "display.rviz")]),
    ])
