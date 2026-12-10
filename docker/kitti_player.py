#!/usr/bin/env python3
"""Stream KITTI .bin scans as PointCloud2 and report Patchwork++ results.

Publishes every `*.bin` in `data_dir` (float32 x, y, z, intensity) on
`/kitti/points` at `rate` Hz, looping forever (or `loops` times), and
subscribes to `/patchworkpp/ground` + `/patchworkpp/nonground` to log how
many points the ground segmentation node classified, so the demo is
observable without a display.
"""

import glob
import os

import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy, qos_profile_sensor_data
from sensor_msgs.msg import PointCloud2, PointField
from std_msgs.msg import Header

FIELDS = [
    PointField(name=n, offset=4 * i, datatype=PointField.FLOAT32, count=1)
    for i, n in enumerate(("x", "y", "z", "intensity"))
]


def to_msg(scan: np.ndarray, header: Header) -> PointCloud2:
    return PointCloud2(
        header=header,
        height=1,
        width=scan.shape[0],
        fields=FIELDS,
        is_bigendian=False,
        point_step=16,
        row_step=16 * scan.shape[0],
        data=scan.astype(np.float32).tobytes(),
        is_dense=True,
    )


class KittiPlayer(Node):
    def __init__(self):
        super().__init__("kitti_player")
        data_dir = self.declare_parameter("data_dir", "/patchwork/data").value
        self.frame_id = self.declare_parameter("frame_id", "base_link").value
        rate = self.declare_parameter("rate", 2.0).value
        self.loops = self.declare_parameter("loops", 0).value  # 0 = forever

        files = sorted(glob.glob(os.path.join(data_dir, "*.bin")))
        if not files:
            raise RuntimeError(f"No .bin scans found in {data_dir}")
        self.scans = [np.fromfile(f, dtype=np.float32).reshape(-1, 4) for f in files]
        self.names = [os.path.basename(f) for f in files]
        self.get_logger().info(f"Loaded {len(files)} scans from {data_dir}")

        self.pub = self.create_publisher(PointCloud2, "/kitti/points", qos_profile_sensor_data)
        out_qos = QoSProfile(
            depth=10,
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
        )
        # stamp -> scan name for scans we published; results are matched on header stamp so that
        # other publishers on the same ROS domain (or TRANSIENT_LOCAL history) are ignored.
        self.sent = {}
        self.partial = {}
        self.create_subscription(PointCloud2, "/patchworkpp/ground", self.on_ground, out_qos)
        self.create_subscription(PointCloud2, "/patchworkpp/nonground", self.on_nonground, out_qos)

        self.idx = 0
        self.done_loops = 0
        self.matched_at = None
        self.timer = self.create_timer(1.0 / rate, self.tick)

    def tick(self):
        # Wait for patchworkpp_node (+1 s for discovery to settle on both ends) so the first
        # scan is not lost: the node subscribes with best-effort SensorDataQoS.
        if self.pub.get_subscription_count() == 0:
            self.matched_at = None
            return
        now = self.get_clock().now()
        if self.matched_at is None:
            self.matched_at = now
        if (now - self.matched_at).nanoseconds < 1e9:
            return
        if self.idx == len(self.scans):
            self.idx = 0
            self.done_loops += 1
            if self.loops and self.done_loops >= self.loops:
                self.get_logger().info("Finished playback")
                self.timer.cancel()
                raise SystemExit
        header = Header(frame_id=self.frame_id, stamp=self.get_clock().now().to_msg())
        self.sent[self._key(header)] = self.names[self.idx]
        self.pub.publish(to_msg(self.scans[self.idx], header))
        self.idx += 1

    @staticmethod
    def _key(header):
        return (header.stamp.sec, header.stamp.nanosec)

    def on_ground(self, msg):
        self._collect(msg, "ground")

    def on_nonground(self, msg):
        self._collect(msg, "nonground")

    def _collect(self, msg, kind):
        key = self._key(msg.header)
        if key not in self.sent:
            return
        counts = self.partial.setdefault(key, {})
        counts[kind] = msg.width * msg.height
        if len(counts) == 2:
            del self.partial[key]
            g, n = counts["ground"], counts["nonground"]
            self.get_logger().info(
                f"{self.sent.pop(key)}: ground={g} nonground={n} "
                f"({100.0 * g / max(g + n, 1):.1f}% ground)"
            )


def main():
    rclpy.init()
    node = KittiPlayer()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
