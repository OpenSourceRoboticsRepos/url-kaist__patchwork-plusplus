# CLAUDE.md

## What this is

Patchwork++ (Lee, Lim, Myung, "Patchwork++: Fast and Robust Ground Segmentation Solving Partial Under-Segmentation
Using 3D Point Cloud", IROS 2022): ground segmentation for 3D LiDAR scans. Two algorithms with the same
input/output API: **Patchwork++** (default; adaptive elevation/flatness thresholds, RNR reflected-noise removal,
RVPF vertical-structure suppression, TGR temporal ground revert) and classic **Patchwork** (fixed thresholds,
optional ATAT). C++ core, pybind11 Python bindings (`pypatchworkpp`) and a ROS 2 node. Repo at v1.4.1.

## Layout

- `cpp/` - CMake project (carries `COLCON_IGNORE`): `patchworkpp/` (Patchwork++ library + `examples/`),
  `patchwork/` (classic Patchwork + `tests/smoke_test.cpp`, built with `-DBUILD_PATCHWORK_TESTS=ON`),
  `common/`, `cmake/` (Eigen fetch + patch), `example_of_find_package/`.
- `python/` (carries `COLCON_IGNORE`): `patchworkpp/pybinding.cpp`, `pyproject.toml`, `tests/` (pytest smoke tests
  for both algorithms), `examples/` (`demo_visualize.py`, `demo_sequential.py` (Open3D), `evaluate_semantickitti.py`,
  `evaluate_ransac_in_semantickitti.py`, `compare_patchwork.py`, `bench_hz.py`, ...).
- `ros/` - ROS 2 package `patchworkpp`: `src/GroundSegmentationServer.cpp` (subscribes `cloud_topic`, publishes
  `/patchworkpp/ground`, `/patchworkpp/nonground`), `launch/patchworkpp.launch.py` (`algorithm:=patchworkpp|patchwork`,
  `visualize`, `cloud_topic`, `base_frame`), `rviz/patchworkpp.rviz`.
- `data/000000.bin` ... `000005.bin` - bundled KITTI scans (float32 x, y, z, intensity).
- `USAGE.md` - evaluation protocols and per-sequence SemanticKITTI numbers; `Makefile` (`pyinstall`,
  `cppinstall`, `*_with_demo`); `scripts/`.

## Build / run (upstream)

```bash
make pyinstall          # pip install ./python/   (make pyinstall_with_demo adds Open3D)
make cppinstall         # cmake -Bcpp/build cpp/ && cmake --build cpp/build
colcon build --packages-select patchworkpp     # in a ROS 2 workspace
ros2 launch patchworkpp patchworkpp.launch.py [algorithm:=patchwork]
```

## Docker (replication)

- `Dockerfile` (`osrf/ros:${ROS_DISTRO}-desktop`, `ROS_DISTRO=humble` by default, `--build-arg ROS_DISTRO=jazzy`
  also supported): builds the C++ core with the classic-Patchwork smoke test, `pip install ./python` and runs
  `pytest -q python/tests` at build time (the build fails if the tests fail), then `colcon build --packages-select
  patchworkpp` in `/ros2_ws` (symlink to `/patchwork`). CPU only, no GPU, no data download.
- `docker/entrypoint.sh` - sources ROS and `/ros2_ws/install`, then execs the command.
- `docker/demo.launch.py` (default CMD `ros2 launch /patchwork/docker/demo.launch.py`): includes the upstream
  `patchworkpp.launch.py` on `/kitti/points` (frame `base_link`, identity TF to the RViz config's fixed frame) plus
  `kitti_player`; args `algorithm` [patchworkpp], `visualize` [false], `rate` [2.0 Hz], `loops` [0 = forever],
  `data_dir` [/patchwork/data]. Shuts down when the player finishes.
- `docker/kitti_player.py` - publishes every `*.bin` in `data_dir` as PointCloud2, subscribes to the node's ground /
  nonground outputs and logs `<scan>: ground=N nonground=M (x% ground)` per scan.
- `docker/fastdds.xml` (`FASTRTPS_DEFAULT_PROFILES_FILE`) - 8 MB shared-memory segment: with the default 512 KB
  segment, ~2 MB best-effort scans fall back to fragmented UDP and ~30% are silently dropped in the container.

```bash
docker build -t patchworkpp .                                   # or --build-arg ROS_DISTRO=jazzy
docker run --rm -it patchworkpp                                 # loops forever; Ctrl-C to stop
docker run --rm -it patchworkpp ros2 launch /patchwork/docker/demo.launch.py loops:=1   # terminates
docker run --rm -it patchworkpp ros2 launch /patchwork/docker/demo.launch.py algorithm:=patchwork
docker run --rm patchworkpp python3 -m pytest -rA /patchwork/python     # Python tests
docker run --rm patchworkpp /patchwork/cpp/build/patchwork/patchwork_smoke
docker run --rm -it -v /path/to/my_scans:/data patchworkpp ros2 launch /patchwork/docker/demo.launch.py data_dir:=/data
# RViz on a Linux X11 host
xhost +local:docker
docker run --rm -it -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
    patchworkpp ros2 launch /patchwork/docker/demo.launch.py visualize:=true
```
For parallel ROS 2 runs on one host add a unique `-e ROS_DOMAIN_ID=<N>`.

Replication result: C++ core, Python bindings (pytest passes at build time) and the ROS 2 node run end-to-end on
the bundled KITTI scans, logging ground/nonground counts per scan. The demo prints per-scan counts only (no
PASS/FAIL line).

Known issues: the SemanticKITTI benchmark (`python/examples/evaluate_semantickitti.py`) needs the full dataset and
was not run, so the paper's accuracy numbers are unchecked.

<!-- osrr-prebuilt-image -->
- Prebuilt image (instead of building): the fork's GitHub Actions workflow (`.github/workflows/osrr-docker.yml`)
  builds this Dockerfile on every push to `osrr-replication` and publishes it as a public package (linux/amd64):
  `docker pull ghcr.io/opensourceroboticsrepos/url-kaist__patchwork-plusplus:demo`
  `docker tag ghcr.io/opensourceroboticsrepos/url-kaist__patchwork-plusplus:demo osrr/url-kaist__patchwork-plusplus:demo`
  then use the same `docker run` command as above. The demo itself still runs locally (data/GPU as noted above).
