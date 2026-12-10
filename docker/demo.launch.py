"""Self-contained ROS2 demo: KITTI scans from data/ -> patchworkpp_node -> (optional) RViz.

    ros2 launch /patchwork/docker/demo.launch.py [algorithm:=patchwork] [visualize:=true] [rate:=2.0] [loops:=0]
"""

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, Shutdown
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

FRAME = "base_link"
# The upstream RViz config uses this fixed frame; alias it to ours with an identity TF.
RVIZ_FRAME = "lexus3/os_center_a_laser_data_frame"


def generate_launch_description():
    algorithm = LaunchConfiguration("algorithm")
    visualize = LaunchConfiguration("visualize")

    return LaunchDescription(
        [
            DeclareLaunchArgument("algorithm", default_value="patchworkpp"),
            DeclareLaunchArgument("visualize", default_value="false"),
            DeclareLaunchArgument("rate", default_value="2.0"),
            DeclareLaunchArgument("loops", default_value="0"),  # 0 = loop forever
            DeclareLaunchArgument("data_dir", default_value="/patchwork/data"),
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource(
                    PathJoinSubstitution(
                        [FindPackageShare("patchworkpp"), "launch", "patchworkpp.launch.py"]
                    )
                ),
                launch_arguments={
                    "algorithm": algorithm,
                    "visualize": visualize,
                    "cloud_topic": "/kitti/points",
                    "base_frame": FRAME,
                    "use_sim_time": "false",
                }.items(),
            ),
            Node(
                package="tf2_ros",
                executable="static_transform_publisher",
                arguments=["--frame-id", RVIZ_FRAME, "--child-frame-id", FRAME],
                condition=IfCondition(visualize),
            ),
            Node(
                executable="/patchwork/docker/kitti_player.py",
                name="kitti_player",
                output="screen",
                on_exit=Shutdown(),  # with loops:=N, the whole demo ends after N passes
                parameters=[
                    {
                        "data_dir": LaunchConfiguration("data_dir"),
                        "frame_id": FRAME,
                        "rate": LaunchConfiguration("rate"),
                        "loops": LaunchConfiguration("loops"),
                    }
                ],
            ),
        ]
    )
