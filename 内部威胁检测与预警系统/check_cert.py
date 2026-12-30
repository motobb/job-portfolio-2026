# -*- coding: utf-8 -*-
"""CERT 数据集体检：下载完先跑这个，确认数据可用再切数据源。

用法：
    python check_cert.py                        # 检查默认目录 data/cert_r4.2
    python check_cert.py --dir "D:/下载/cert"   # 检查指定目录

检查项：
    ① 文件是否齐全（logon / device / file / email / answers）
    ② 各 CSV 能否读取、日期格式是否匹配
    ③ 用户数、内鬼数是否符合 r4.2 口径（约 1000 人 / 70 个内鬼）
    ④ 版本识别：如果只有 5 个内鬼，会提示「这是 r6.2，不能当主数据集」
    ⑤ 试跑一次完整加载（load_cert_logs），看整条链路通不通

全绿之后：改 config.py 的 DATA_SOURCE = "cert"，重跑 run_daily.py。
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import config

REQUIRED = ["logon", "device", "file", "email"]
ANSWERS = ["answers/insiders.csv", "answers/insider.csv"]
DATE_FORMAT = "%m/%d/%Y %H:%M:%S"

ok = 0
warn = 0
fail = 0


def report(status: str, msg: str):
    global ok, warn, fail
    icon = {"ok": "[OK]  ", "warn": "[警告]", "fail": "[失败]"}[status]
    if status == "ok":
        ok += 1
    elif status == "warn":
        warn += 1
    else:
        fail += 1
    print(f"{icon} {msg}")


def check_files(root: Path):
    print("── ① 文件齐全性 ──")
    for name in REQUIRED:
        single = root / f"{name}.csv"
        monthly = sorted((root / name).glob("*.csv")) if (root / name).is_dir() else []
        if single.exists():
            size = single.stat().st_size / 1048576
            report("ok", f"{name}.csv 存在（{size:.1f} MB）")
        elif monthly:
            total = sum(p.stat().st_size for p in monthly) / 1048576
            report("ok", f"{name}/ 分月文件 {len(monthly)} 个（共 {total:.1f} MB）")
        else:
            report("fail", f"{name}.csv 缺失")

    if any((root / a).exists() for a in ANSWERS):
        report("ok", "answers/insiders.csv 内鬼标注存在")
    else:
        report("fail", "answers/insiders.csv 缺失（没有真值就没法评估）")

    psych = root / "psychometric.csv"
    if psych.exists():
        report("ok", "psychometric.csv 存在（可选，作额外特征）")
    else:
        report("warn", "psychometric.csv 不存在（可选，不影响主流程）")


def read_one(root: Path, name: str) -> pd.DataFrame | None:
    single = root / f"{name}.csv"
    if single.exists():
        return pd.read_csv(single)
    monthly = sorted((root / name).glob("*.csv"))
    if monthly:
        return pd.concat([pd.read_csv(p) for p in monthly], ignore_index=True)
    return None


def check_csv(root: Path, name: str, expect_cols: list[str], date_col: str = "date"):
    df = read_one(root, name)
    if df is None:
        report("fail", f"{name}：无法读取")
        return None
    missing = [c for c in expect_cols if c not in df.columns]
    if missing:
        report("warn", f"{name}：缺列 {missing}（实际列：{list(df.columns)[:8]}...）")
    else:
        report("ok", f"{name}：{len(df):,} 行，列齐全 {expect_cols}")

    if date_col in df.columns:
        parsed = pd.to_datetime(df[date_col], format=DATE_FORMAT, errors="coerce")
        rate = parsed.notna().mean()
        if rate > 0.98:
            report("ok", f"{name}：日期解析成功率 {rate:.1%}"
                         f"（{parsed.min()} ~ {parsed.max()}）")
        elif rate > 0.8:
            report("warn", f"{name}：日期解析成功率仅 {rate:.1%}，请核对格式")
        else:
            report("fail", f"{name}：日期解析失败率过高（成功率 {rate:.1%}），格式不匹配")
    return df


def check_labels(root: Path, logon: pd.DataFrame | None):
    print("\n── ③ 口径与版本识别 ──")
    ans = None
    for a in ANSWERS:
        p = root / a
        if p.exists():
            ans = pd.read_csv(p)
            break
    if ans is None:
        report("fail", "读不到内鬼标注，跳过版本识别")
        return

    col = "user" if "user" in ans.columns else ans.columns[0]
    insiders = set(ans[col].astype(str).str.strip())
    n_ins = len(insiders)
    n_users = logon["user"].nunique() if logon is not None and "user" in logon.columns else -1

    report("ok", f"内鬼标注：{n_ins} 个内鬼（标注文件 {len(ans)} 行）")
    if n_users > 0:
        report("ok", f"日志覆盖用户数：{n_users} 人")

    # 版本判断（r4.2 ≈ 1000 人 / 70 内鬼；r6.2 ≈ 4000 人 / 5 内鬼）
    if n_ins <= 10:
        report("fail", f"只有 {n_ins} 个内鬼 —— 这是 r6.2 的特征！"
                       f"论文主数据集必须用 r4.2（约 70 个内鬼），请重新下载")
    elif n_ins < 30:
        report("warn", f"{n_ins} 个内鬼，偏少，请确认是否为 r4.2 完整版")
    else:
        report("ok", f"内鬼数量符合 r4.2 口径（约 70 个），版本正确")

    if n_users > 2000:
        report("warn", f"{n_users} 人，多于 r4.2 的 1000 人，可能拿的是 r6.2")
    elif n_users > 0:
        report("ok", "用户规模符合 r4.2（约 1000 人）")


def check_pipeline(root: Path):
    print("\n── ④ 完整加载试跑 ──")
    try:
        from src.cert_loader import load_cert_logs
        logs = load_cert_logs(root)
        n = len(logs)
        report("ok", f"load_cert_logs 成功：{n:,} 条统一格式日志，"
                     f"{logs['user_id'].nunique()} 个用户，"
                     f"其中内鬼行为记录 {int(logs['true_label'].sum()):,} 条")
        report("ok", "数据已可直接跑流水线（config.DATA_SOURCE='cert'）")
    except Exception as e:
        report("fail", f"完整加载失败：{type(e).__name__}: {e}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(config.CERT_DIR),
                    help="CERT 数据目录（默认 config.CERT_DIR）")
    args = ap.parse_args()
    root = Path(args.dir)

    print(f"CERT 数据体检：{root}")
    print("=" * 64)
    if not root.exists():
        report("fail", f"目录不存在：{root}")
        print(f"\n请先把数据解压到该目录，或用 --dir 指定实际路径。")
        sys.exit(1)

    check_files(root)
    print("\n── ② CSV 可读性 ──")
    logon = check_csv(root, "logon", ["id", "date", "user", "pc", "activity"])
    check_csv(root, "device", ["id", "date", "user", "pc", "activity"])
    # r4.2 的 file.csv 是「filename + content」结构（没有 activity 列），
    # r6.2 之后才有 activity（File Open/Write/Copy）。两种都接受，只列公共列。
    check_csv(root, "file", ["id", "date", "user", "pc", "filename"])
    check_csv(root, "email", ["id", "date", "user", "pc", "to", "from"])
    check_labels(root, logon)

    if fail == 0:
        check_pipeline(root)

    print("\n" + "=" * 64)
    print(f"体检结果：{ok} 项通过 / {warn} 项警告 / {fail} 项失败")
    if fail == 0 and warn == 0:
        print("✅ 数据可用。下一步：config.py 里 DATA_SOURCE = \"cert\"，然后 python run_daily.py")
    elif fail == 0:
        print("⚠️  有警告但可用，建议先核对警告项再跑正式实验。")
    else:
        print("❌ 有失败项，先解决后再跑实验。")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
