from __future__ import annotations

import json
import sqlite3
import statistics
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class TopicStats:
    name: str
    msg_type: str
    count: int
    bytes_total: int
    duration_s: float
    hz: float
    median_gap_ms: float
    max_gap_ms: float
    bandwidth_kbs: float
    gap_anomalies: int


@dataclass(frozen=True)
class BagReport:
    path: str
    db_files: list[str]
    duration_s: float
    total_messages: int
    total_bytes: int
    topics: list[TopicStats]


def _resolve_db_files(target: Path) -> list[Path]:
    if target.is_file():
        if target.suffix.lower() != ".db3":
            raise ValueError(f"Expected a .db3 rosbag2 file or directory, got: {target}")
        return [target]
    if target.is_dir():
        files = sorted(p for p in target.glob("*.db3") if p.is_file())
        if not files:
            raise FileNotFoundError(f"No .db3 files found in directory: {target}")
        return files
    raise FileNotFoundError(f"Bag path does not exist: {target}")


def inspect_bag(path: str | Path, gap_factor: float = 3.0) -> BagReport:
    """Inspect one rosbag2 .db3 file or a bag directory containing .db3 splits."""
    target = Path(path).resolve()
    db_files = _resolve_db_files(target)

    topic_types: dict[str, str] = {}
    topic_timestamps: dict[str, list[int]] = {}
    topic_bytes: dict[str, int] = {}

    global_min_ns: int | None = None
    global_max_ns: int | None = None

    for db_file in db_files:
        conn = sqlite3.connect(f"file:{db_file}?mode=ro", uri=True)
        try:
            cur = conn.cursor()
            topics_by_id = {
                row[0]: (row[1], row[2])
                for row in cur.execute("SELECT id, name, type FROM topics")
            }
            for _tid, (name, msg_type) in topics_by_id.items():
                topic_types.setdefault(name, msg_type)
                topic_timestamps.setdefault(name, [])
                topic_bytes.setdefault(name, 0)

            for topic_id, ts_ns, size in cur.execute(
                "SELECT topic_id, timestamp, length(data) FROM messages ORDER BY timestamp ASC"
            ):
                info = topics_by_id.get(topic_id)
                if info is None:
                    continue
                name = info[0]
                ts_int = int(ts_ns)
                topic_timestamps[name].append(ts_int)
                topic_bytes[name] += int(size or 0)
                if global_min_ns is None or ts_int < global_min_ns:
                    global_min_ns = ts_int
                if global_max_ns is None or ts_int > global_max_ns:
                    global_max_ns = ts_int
        finally:
            conn.close()

    total_duration_s = (
        max(0.0, (global_max_ns - global_min_ns) / 1e9)
        if global_min_ns is not None and global_max_ns is not None
        else 0.0
    )

    stats: list[TopicStats] = []
    for name in sorted(topic_types):
        ts_list = sorted(topic_timestamps.get(name, []))
        count = len(ts_list)
        total_b = topic_bytes.get(name, 0)
        if count >= 2:
            dur_s = max(0.0, (ts_list[-1] - ts_list[0]) / 1e9)
            gaps_ms = [(ts_list[i] - ts_list[i - 1]) / 1e6 for i in range(1, count)]
            median_gap = statistics.median(gaps_ms)
            max_gap = max(gaps_ms)
            threshold = median_gap * gap_factor if median_gap > 0 else float("inf")
            anomalies = sum(1 for g in gaps_ms if g > threshold)
            hz = (count - 1) / dur_s if dur_s > 0 else 0.0
            bw_kbs = (total_b / 1024.0) / dur_s if dur_s > 0 else 0.0
        else:
            dur_s = 0.0
            median_gap = 0.0
            max_gap = 0.0
            anomalies = 0
            hz = 0.0
            bw_kbs = 0.0

        stats.append(
            TopicStats(
                name=name,
                msg_type=topic_types[name],
                count=count,
                bytes_total=total_b,
                duration_s=round(dur_s, 3),
                hz=round(hz, 2),
                median_gap_ms=round(median_gap, 2),
                max_gap_ms=round(max_gap, 2),
                bandwidth_kbs=round(bw_kbs, 2),
                gap_anomalies=anomalies,
            )
        )

    return BagReport(
        path=str(target),
        db_files=[p.name for p in db_files],
        duration_s=round(total_duration_s, 3),
        total_messages=sum(s.count for s in stats),
        total_bytes=sum(s.bytes_total for s in stats),
        topics=stats,
    )


def _fmt_bytes(num: int) -> str:
    if num >= 1024 * 1024:
        return f"{num / (1024 * 1024):.2f} MB"
    if num >= 1024:
        return f"{num / 1024:.1f} KB"
    return f"{num} B"


def format_report(report: BagReport, fmt: str = "table") -> str:
    if fmt == "json":
        return json.dumps(asdict(report), indent=2, ensure_ascii=False)

    if fmt == "markdown":
        lines = [
            f"### ROS 2 Bag Summary (`{Path(report.path).name}`)",
            "",
            f"- **Duration**: {report.duration_s:.2f}s | **Messages**: {report.total_messages:,} | **Payload**: {_fmt_bytes(report.total_bytes)} | **Files**: {len(report.db_files)}",
            "",
            "| Topic | Type | Count | Hz | Median Gap | Max Gap | Bandwidth | Drops |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for t in report.topics:
            lines.append(
                f"| `{t.name}` | `{t.msg_type}` | {t.count:,} | {t.hz:.1f} | {t.median_gap_ms:.1f} ms | {t.max_gap_ms:.1f} ms | {t.bandwidth_kbs:.1f} KB/s | {t.gap_anomalies} |"
            )
        return "\n".join(lines)

    lines = [
        f"Bag: {report.path}",
        f"Files: {', '.join(report.db_files)} | Duration: {report.duration_s:.2f}s | Messages: {report.total_messages:,} | Payload: {_fmt_bytes(report.total_bytes)}",
        "",
        f"{'Topic':<28} {'Count':>8} {'Hz':>7} {'Med(ms)':>8} {'Max(ms)':>8} {'KB/s':>9} {'Drops':>6}",
        "-" * 80,
    ]
    for t in report.topics:
        lines.append(
            f"{t.name:<28} {t.count:>8} {t.hz:>7.1f} {t.median_gap_ms:>8.1f} {t.max_gap_ms:>8.1f} {t.bandwidth_kbs:>9.1f} {t.gap_anomalies:>6}"
        )
    return "\n".join(lines)
