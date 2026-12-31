import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from ros2_bag_peek import format_report, inspect_bag


def create_synthetic_bag(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE topics (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                serialization_format TEXT NOT NULL,
                offered_qos_profiles TEXT NOT NULL
            );
            CREATE TABLE messages (
                id INTEGER PRIMARY KEY,
                topic_id INTEGER NOT NULL,
                timestamp INTEGER NOT NULL,
                data BLOB NOT NULL
            );
            """
        )
        conn.execute(
            "INSERT INTO topics VALUES (1, '/camera/color/image_raw', 'sensor_msgs/msg/Image', 'cdr', '')"
        )
        conn.execute(
            "INSERT INTO topics VALUES (2, '/imu/data', 'sensor_msgs/msg/Imu', 'cdr', '')"
        )
        base = 1_700_000_000_000_000_000
        # 30 Hz camera with one simulated 180 ms frame drop gap
        cam_offsets_ms = [0, 33, 66, 99, 279, 312, 345]
        for idx, ms in enumerate(cam_offsets_ms, start=1):
            conn.execute(
                "INSERT INTO messages VALUES (?, 1, ?, ?)",
                (idx, base + ms * 1_000_000, b"\x00" * 4096),
            )
        # 100 Hz IMU steady
        for i in range(10):
            conn.execute(
                "INSERT INTO messages VALUES (?, 2, ?, ?)",
                (100 + i, base + i * 10_000_000, b"\x01" * 128),
            )
        conn.commit()
    finally:
        conn.close()


class TestRos2BagPeek(unittest.TestCase):
    def test_inspects_topics_hz_bandwidth_and_drop_anomalies(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            bag_dir = Path(tmp) / "slam_run_0"
            bag_dir.mkdir()
            create_synthetic_bag(bag_dir / "slam_run_0_0.db3")

            report = inspect_bag(bag_dir)
            self.assertEqual(report.total_messages, 17)
            self.assertEqual(len(report.topics), 2)

            cam = next(t for t in report.topics if t.name == "/camera/color/image_raw")
            imu = next(t for t in report.topics if t.name == "/imu/data")

            self.assertEqual(cam.count, 7)
            self.assertEqual(cam.gap_anomalies, 1)
            self.assertAlmostEqual(cam.median_gap_ms, 33.0, delta=0.5)
            self.assertAlmostEqual(cam.max_gap_ms, 180.0, delta=0.5)

            self.assertEqual(imu.count, 10)
            self.assertEqual(imu.gap_anomalies, 0)
            self.assertAlmostEqual(imu.hz, 100.0, delta=0.5)

            md = format_report(report, fmt="markdown")
            self.assertIn("/camera/color/image_raw", md)
            parsed = json.loads(format_report(report, fmt="json"))
            self.assertEqual(parsed["total_messages"], 17)


if __name__ == "__main__":
    unittest.main()
