# Test-Bench Vehicle

A small car for testing self-driving sensors, made for the UTS Motorsports Autonomous team (now defunct). I designed it in four days and we built it in two and a half, in time for UTS Tech Fest 2024.

![Building the car on the workshop floor](docs/media/1719583870771.jpg)

[Read the full write-up on my portfolio](https://john-a-chen.github.io/projects/test-bench-vehicle.html)

## What it is for

The team needed something small to try sensors and electronics on before risking a full-size car. It has a square-tube frame on a plywood base, steering, and a tall mount for sensors such as a LiDAR or camera. Most parts bolt to the base, so they can be moved without redesigning the car.

It was finished before the team had software to run on it, so its first job was the Tech Fest stand.

## Open the CAD

It was made in SolidWorks 2021. Some parts show rebuild errors because it was done quickly and I was much less experienced then.

```text
cad/
  assemblies/custom/   my assemblies
  assemblies/assi/     ASSI light assemblies (not my work)
  parts/custom/        my parts
  parts/assi/          ASSI light parts (not my work)
  parts/toolbox/       standard SolidWorks hardware
  exports/             STEP model of one bought part
docs/
  drawings/            PDF drawings
  media/               photos and clips
ros2/                  ROS 2 model of the car, for RViz on Ubuntu
tools/                 script that rebuilds the ROS 2 model from the CAD
```

## See it in ROS 2

The car is also a ROS 2 model with working steering. Its weight and dimensions are in the same place: [ros2/test_bench_vehicle_description](ros2/test_bench_vehicle_description/README.md).

## What I learned

- With under a week from start to finish, assembly order matters more than any single part.
- Most of the design was deciding how each part mounts to the base, and whether to use plywood or acrylic.

## What comes next

- Rebuild it almost entirely from 3D-printed parts.
- Tidy the wiring and add more sensors.
- Make the chassis stiffer but keep the mounts movable.
