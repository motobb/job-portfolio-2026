# -*- coding: utf-8 -*-
"""每日流水线命令行入口。

用法：
    python run_daily.py                  # 用模拟数据跑一遍（默认）
    python run_daily.py --source cert     # 用 CERT r4.2 跑（先改 config.CERT_DIR）
    python run_daily.py --reset           # 先清库再跑，等价于默认行为

正式部署时把这条命令挂到 Windows 任务计划程序（每天 1:00）即可。
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
from src.pipeline import run


def main():
    parser = argparse.ArgumentParser(description="内部威胁检测与预警 · 每日流水线")
    parser.add_argument("--source", choices=["simulate", "cert"], default=None,
                        help="数据源：simulate（模拟）/ cert（CERT r4.2）")
    parser.add_argument("--db", default=None, help="自定义 SQLite 路径")
    parser.add_argument("--bundle", default=None, help="自定义模型包路径")
    args = parser.parse_args()

    print("=" * 64)
    print("内部威胁检测与预警系统 · 每日流水线")
    print("=" * 64)
    run(source=args.source or config.DATA_SOURCE,
        db_path=args.db or config.DB_PATH,
        bundle_path=args.bundle or config.BUNDLE_PATH)


if __name__ == "__main__":
    main()