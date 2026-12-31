from __future__ import annotations

import argparse
import sys

from .inspector import format_report, inspect_bag


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ros2-bag-peek",
        description="Inspect ROS 2 rosbag2 (.db3) topics, Hz rates, bandwidth, and frame-drop gaps without ROS 2.",
    )
    parser.add_argument("bag", help="Path to a .db3 file or rosbag2 directory")
    parser.add_argument("--format", choices=["table", "markdown", "json"], default="table", help="Output format")
    parser.add_argument("--gap-factor", type=float, default=3.0, help="Gap anomaly multiplier over median interval (default: 3.0)")
    args = parser.parse_args(argv)

    try:
        report = inspect_bag(args.bag, gap_factor=args.gap_factor)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(format_report(report, fmt=args.format))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
