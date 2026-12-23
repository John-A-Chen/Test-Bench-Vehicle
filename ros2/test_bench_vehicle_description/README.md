# test_bench_vehicle_description

The Test-Bench Vehicle as a ROS 2 robot model, exported from `Chassis7.SLDASM`.

## Run it on Ubuntu

```bash
mkdir -p ~/ros2_ws/src
ln -s "$(pwd)/ros2/test_bench_vehicle_description" ~/ros2_ws/src/     # from the TB-Vehicle folder
cd ~/ros2_ws
rosdep install --from-paths src --ignore-src -y
colcon build --symlink-install
source install/setup.bash
ros2 launch test_bench_vehicle_description display.launch.py
```

RViz opens with a steering slider and a wheel slider.

## The numbers

| | |
| --- | --- |
| Weight, CAD parts only | 10.8 kg |
| Weight on the front wheels | 47 % |
| Centre of mass | 0.336 m ahead of the rear axle, 0.097 m above the ground |
| Wheelbase | 0.711 m |
| Track, front and rear | 0.551 m and 0.567 m |
| Wheel | 151 mm across, 33 mm wide |
| Full steering lock (servo at 60 degrees) | inner wheel 30.8, outer 15.5 degrees |
| Top speed, no load | 0.92 m/s |

Everything, including inertia and weight by material, is in `config/vehicle.json`.

**The weight is an estimate.** The CAD has no battery, computer or wiring, and most parts had no usable material.
The wheels are a guess at 0.5 kg each. Weigh the real car, then change the numbers at the top of `tools/export_ros2.py`.

## Good to know

- `base_link` is the middle of the rear axle. x points forwards, y left, z up.
- Both rear wheels are fixed to one shaft, so there is no differential and they scrub in corners.
- `scripts/steering.py` works out both front wheels from the servo angle. It uses the real tie rods.
- To rebuild after a CAD change, run `python tools/export_ros2.py` on Windows, then `python tools/check_ros2.py`.
