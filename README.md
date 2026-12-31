<div align="center">

# ros2-bag-peek

**无需安装 ROS 2 的零依赖 `rosbag2` (`.db3`) 体检与丢帧分析工具**

在 Windows / macOS / Linux 上直接读取 ROS 2 SQLite 录制包，秒级统计每个 Topic 的消息数、实际频率（Hz）、带宽占用与帧间隔抖动 / 丢帧异常，适合 SLAM 与导航数据集快速验包。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-%E2%89%A53.10-3776AB)](https://www.python.org/)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-0-e62845)](./pyproject.toml)

</div>

---

## 特性

- **纯标准库零依赖**：仅使用 Python 内置 `sqlite3` 与 `statistics`，无需在宿主机安装 ROS 2 或任何第三方包。
- **自动识别丢帧卡顿**：计算每个 Topic 的中位帧间隔（Median Gap）与最大帧间隔（Max Gap），自动标记超过 `gap-factor × median`（默认 3 倍）的异常掉帧。
- **多格式报告**：支持终端表格、Markdown（可直接贴进实验记录/PR）与 JSON 输出，支持单 `.db3` 文件或包含分片的录制目录。

## 快速使用

```bash
# 直接运行（免安装）
PYTHONPATH=src python -m ros2_bag_peek.cli /path/to/slam_bag_dir

# 或本地可编辑安装后使用
pip install -e .
ros2-bag-peek ./slam_bag_dir --format markdown --gap-factor 2.5
```

## 测试

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

## 许可证

[MIT](./LICENSE)
