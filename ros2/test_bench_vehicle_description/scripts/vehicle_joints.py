#!/usr/bin/env python3
"""Turns the servo and rear axle positions into every joint angle, so the steering linkage moves properly.

Reads  /actuator_states  (sensor_msgs/JointState): servo_joint and rear_axle_joint, in radians.
Sends  /joint_states     with all 8 joints.
"""
import os
import sys

import rclpy
from ament_index_python.packages import get_package_share_directory
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from sensor_msgs.msg import JointState

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import steering  # noqa: E402


class VehicleJoints(Node):
    def __init__(self):
        super().__init__("vehicle_joints")
        self.vehicle = steering.load(os.path.join(get_package_share_directory("test_bench_vehicle_description"), "config", "vehicle.json"))
        self.actuators = {"servo_joint": 0.0, "rear_axle_joint": 0.0}
        self.publisher = self.create_publisher(JointState, "joint_states", 10)
        self.create_subscription(JointState, "actuator_states", self.on_actuators, 10)
        self.create_timer(0.05, self.publish)

    def on_actuators(self, msg):
        for joint, position in zip(msg.name, msg.position):
            if joint in self.actuators:
                self.actuators[joint] = position

    def publish(self):
        axle = self.actuators["rear_axle_joint"]
        joints = {"rear_axle_joint": axle, "left_wheel_joint": axle, "right_wheel_joint": axle,
                  **steering.solve(self.vehicle, self.actuators["servo_joint"])}
        out = JointState(name=list(joints), position=list(joints.values()))
        out.header.stamp = self.get_clock().now().to_msg()
        self.publisher.publish(out)


def main():
    rclpy.init()
    try:
        rclpy.spin(VehicleJoints())
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


if __name__ == "__main__":
    main()
