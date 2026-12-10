# Patchwork++ / Patchwork — C++ core, Python bindings and ROS2 node in one image.
#
# Build:   docker build -t patchworkpp .
#          docker build --build-arg ROS_DISTRO=jazzy -t patchworkpp:jazzy .
#
# Run the ROS2 demo headless (streams data/*.bin through the node, logs ground/nonground counts):
#          docker run --rm -it patchworkpp
#          docker run --rm -it patchworkpp ros2 launch /patchwork/docker/demo.launch.py algorithm:=patchwork
#
# Run the ROS2 demo with RViz (Linux host with X11):
#          xhost +local:docker
#          docker run --rm -it -e DISPLAY=$DISPLAY -v /tmp/.X11-unix:/tmp/.X11-unix \
#              patchworkpp ros2 launch /patchwork/docker/demo.launch.py visualize:=true
#
# Other entry points:
#          docker run --rm patchworkpp python3 -m pytest -rA /patchwork/python     # Python unit tests
#          docker run --rm patchworkpp /patchwork/cpp/build/patchwork/patchwork_smoke
#          docker run --rm -it -v /path/to/my_scans:/data patchworkpp \
#              ros2 launch /patchwork/docker/demo.launch.py data_dir:=/data

ARG ROS_DISTRO=humble
FROM osrf/ros:${ROS_DISTRO}-desktop

ENV DEBIAN_FRONTEND=noninteractive \
    PIP_BREAK_SYSTEM_PACKAGES=1 \
    PIP_NO_CACHE_DIR=1 \
    FASTRTPS_DEFAULT_PROFILES_FILE=/patchwork/docker/fastdds.xml

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential cmake git libtbb-dev \
        python3-pip python3-dev python3-numpy python3-pytest \
    && rm -rf /var/lib/apt/lists/*

COPY . /patchwork
WORKDIR /patchwork

# C++ core (+ classic Patchwork smoke test binary)
RUN cmake -S cpp -B cpp/build -DCMAKE_BUILD_TYPE=Release -DBUILD_PATCHWORK_TESTS=ON \
    && cmake --build cpp/build -j"$(nproc)"

# Python bindings (pypatchworkpp), checked against the bundled KITTI scans
RUN python3 -m pip install --upgrade pip \
    && python3 -m pip install -v ./python \
    && python3 -m pytest -q python/tests

# ROS2 package: colcon only sees ros/ (cpp/ and python/ carry COLCON_IGNORE)
RUN mkdir -p /ros2_ws/src && ln -s /patchwork /ros2_ws/src/patchwork-plusplus \
    && . /opt/ros/${ROS_DISTRO}/setup.sh \
    && cd /ros2_ws \
    && colcon build --packages-select patchworkpp --event-handlers console_direct+ \
    && rm -rf build log

RUN chmod +x docker/entrypoint.sh docker/kitti_player.py

ENTRYPOINT ["/patchwork/docker/entrypoint.sh"]
CMD ["ros2", "launch", "/patchwork/docker/demo.launch.py"]
