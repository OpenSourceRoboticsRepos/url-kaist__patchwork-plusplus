---
venue: IROS
year: 2022
repo: url-kaist__patchwork-plusplus
url: https://github.com/url-kaist/patchwork-plusplus
commit: 3e6903a
paper: "Patchwork++: Fast and Robust Ground Segmentation Solving Partial Under-Segmentation Using 3D Point Cloud"
languages: C++, Python (pybind11)
ros: ROS 2 Humble (also Jazzy via build arg)
upstream_docker: none
replication_files: CLAUDE.md, Dockerfile, docker/demo.launch.py, docker/kitti_player.py, docker/entrypoint.sh, docker/fastdds.xml
base_image: osrf/ros:humble-desktop
gpu_required: "no"
data: bundled (KITTI scans in data/*.bin)
demo: kitti_player streams data/*.bin to patchworkpp_node and logs ground/nonground counts per scan (patchworkpp or classic patchwork); pytest during build
run_command: docker build -t patchworkpp . && docker run --rm -it patchworkpp
result: success
result_detail: C++ core, Python bindings (pytest passes at build time) and ROS 2 node run end-to-end on the bundled KITTI scans (reported in the replication notes)
fixes: Fast DDS profile with 8 MB SHM segment (otherwise ~30% of 2 MB best-effort scans dropped in the container)
image_size: "-"
build_minutes: "-"
work_minutes: "-"
date: "2026-12-04"
---

## Summary

Replicated before this log series started (reference replication no. 2). Log reconstructed on 2026-12-04 from the files left in the repository; the image is not present on the current host, so the demo was not re-run here.

## Repository

Ground segmentation for 3D LiDAR (Patchwork++ and classic Patchwork) with a C++ core, pybind11 bindings and a ROS 2 node. See `CLAUDE.md` in the repository.

## Steps

1. New `Dockerfile` on `osrf/ros:${ROS_DISTRO}-desktop`: builds the C++ core with the classic-Patchwork smoke test, installs `pypatchworkpp` and runs pytest, builds the ROS 2 package with colcon.
2. `docker/kitti_player.py` publishes the bundled scans and logs the node's results; `docker/demo.launch.py` wires it (args `algorithm`, `visualize`, `rate`, `loops`, `data_dir`).
3. Found frame drops inside the container and fixed them with `docker/fastdds.xml`.

## Result

Per-scan ground/nonground counts logged for each bundled KITTI scan; pytest passes during build.

## How to reproduce

See the header of `Dockerfile` (`loops:=N` makes the demo terminate).

## Limitations / notes

The SemanticKITTI benchmark (`evaluate_semantickitti.py`) needs the full dataset and was not run.

## Comparison with Reproducibility of Robotics Research Papers With ROS 2 (2026)

The paper (Table II) lists Patchwork++ as compiling and executing without errors, with maximum documentation scores (B 5, D 5, E 5) and weaker version and container support (V 3, C 4). The ROS2Rep Dockerfile uses `osrf/ros:jazzy-desktop-full`, clones the repository, builds only the `patchworkpp` package with colcon, downloads an MCAP bag (`lexus3-2024-04-05-gyor`) and launches a `demo.launch.py` on it.

- **Agrees:** the repository builds and runs without code changes, as in the paper. This replication used Humble (Jazzy is selectable through a build argument), and the build also runs the C++ smoke test and the Python bindings test (`pytest`).
- **Different data:** it streams the bundled KITTI `.bin` scans through a small `kitti_player` node and logs ground and non-ground counts per scan, instead of an external bag. This needs no download and gives numbers.
- **New finding:** inside a container about 30% of the 2 MB best-effort scans were dropped by Fast DDS shared memory, which an 8 MB SHM profile (`docker/fastdds.xml`) fixed. This is not reported in the paper's text.
- **Difference in scope:** both stop at executing the demo. The SemanticKITTI benchmark (`evaluate_semantickitti.py`) of the paper was not run here, so the accuracy numbers of the paper remain unchecked.
