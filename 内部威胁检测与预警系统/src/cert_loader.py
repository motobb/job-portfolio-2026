# -*- coding: utf-8 -*-
"""CERT r4.2 数据集读取与字段映射。

作用：把 CERT 的各 csv 转成平台统一的日志格式
    user_id, date, hour, action, resource, is_sensitive, true_label
之后特征、模型、看板全部不用改——这就是「数据源可切换」的意义。

⚠️ 口径说明（写论文/答辩都要一致）：
  1. 主数据集用 r4.2（1000 人、70 个内鬼），不用 r6.2（只有 5 个内鬼，指标不可信）。
  2. r4.2 的 logon.csv 只有 Logon / Logoff，**没有登录失败记录**，
     所以 F2（登录失败次数）在真实数据上恒为 0。论文里如实说明，
     不要拿模拟数据的 F2 当成真实结论。
  3. CERT 没有「敏感资源」标注，本模块按 config.SENSITIVE_MODE 自建，两种口径：
     · "rarity"    ：组织内访问人数占比 < 5% 的资源算敏感（模拟数据用，
                     那里的资源名会重复出现）。
     · "extension" ：高风险文件类型（.zip/.rar/.7z/.exe）算敏感（r4.2 必须用这个）。
     ⚠️ 为什么 r4.2 不能用 rarity：r4.2 的 filename 是「事件级唯一标识」——
        445,581 条文件日志对应 445,581 个不同文件名，没有共享资源，
        按访问人数算会让每个文件都成为「只有 1 人访问」的稀有资源，
        敏感标记退化为全 1。这是实测结论，论文里要作为口径调整的依据写明。
  4. device.csv 的 Connect（U 盘接入）计入导出类行为（外带信号）。
  5. http.csv 体积巨大且对 14 项特征贡献很小，跳过。

数据目录结构（r4.2）：
  cert_r4.2/
    logon.csv  device.csv  file.csv  email.csv  psychometric.csv
    LDAP/      answers/insiders.csv
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

try:                                   # config 在项目根目录
    import config as _cfg
except ImportError:                    # 单独运行本模块时给默认值
    _cfg = None

SENSITIVE_RATIO = 0.05        # rarity 口径：访问人数占比低于 5% 的资源视为敏感
SENSITIVE_EXTS = ("zip", "rar", "7z", "exe")   # extension 口径：高风险文件类型
DATE_FORMAT = "%m/%d/%Y %H:%M:%S"


def _mode() -> str:
    return getattr(_cfg, "SENSITIVE_MODE", "rarity") if _cfg else "rarity"


def _exts() -> tuple:
    return tuple(getattr(_cfg, "SENSITIVE_EXTS", SENSITIVE_EXTS)) if _cfg else SENSITIVE_EXTS


def _read_csvs(cert_dir: Path, name: str, usecols=None) -> pd.DataFrame:
    """兼容两种目录结构：单文件 r4.2/logon.csv，或分月 r6.2/logon/2010-01.csv。

    usecols 用于只读需要的列——file.csv 的 content、email.csv 的 content
    合计上 GB，读了纯属浪费内存。
    """
    def _read(p):
        if usecols:
            try:
                return pd.read_csv(p, usecols=list(usecols))
            except ValueError:          # 列名对不上就退回全读
                return pd.read_csv(p)
        return pd.read_csv(p)

    single = cert_dir / f"{name}.csv"
    if single.exists():
        return _read(single)
    monthly = sorted((cert_dir / name).glob("*.csv"))
    if monthly:
        return pd.concat([_read(p) for p in monthly], ignore_index=True)
    raise FileNotFoundError(f"找不到 {name}.csv（{cert_dir}）")


def _to_datetime(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s, format=DATE_FORMAT, errors="coerce")


def load_insiders(cert_dir: Path) -> set:
    """内鬼名单（answers/insiders.csv，列名在不同版本里可能是 user / id）。"""
    ans_dir = cert_dir / "answers"
    for cand in ("insiders.csv", "insider.csv"):
        p = ans_dir / cand
        if p.exists():
            df = pd.read_csv(p)
            col = "user" if "user" in df.columns else df.columns[0]
            return set(df[col].astype(str).str.strip())
    raise FileNotFoundError(f"{ans_dir} 下没有内鬼标注文件")


def _sensitive_resources(file_df: pd.DataFrame) -> set:
    """rarity 口径：访问人数占比 < SENSITIVE_RATIO 的资源判为敏感（返回资源名集合）。"""
    per_res = file_df.groupby("filename")["user"].nunique()
    total_users = max(file_df["user"].nunique(), 1)
    ratio = per_res / total_users
    return set(ratio[ratio < SENSITIVE_RATIO].index.astype(str))


def _mark_sensitive(file_df: pd.DataFrame) -> pd.Series:
    """给每条文件访问打敏感标记（0/1），口径由 config.SENSITIVE_MODE 决定。"""
    if _mode() == "extension":
        ext = (file_df["filename"].astype(str).str.rsplit(".", n=1).str[-1]
               .str.lower())
        return ext.isin(_exts()).astype(int)
    sensitive = _sensitive_resources(file_df)
    return file_df["filename"].astype(str).isin(sensitive).astype(int)


def load_cert_logs(cert_dir) -> pd.DataFrame:
    """读取 CERT 数据，返回统一格式的日志表。"""
    cert_dir = Path(cert_dir)
    if not cert_dir.exists():
        raise FileNotFoundError(
            f"CERT 数据目录不存在：{cert_dir}\n"
            f"请到 CMU SEI 官网下载 r4.2，解压到该目录（或改 config.CERT_DIR）。")

    frames = []

    # ---- logon.csv：登录（无登录失败记录，F2 恒为 0）----
    logon = _read_csvs(cert_dir, "logon")
    logon["dt"] = _to_datetime(logon["date"])
    logon = logon[logon["activity"].str.lower().str.startswith("logon")]
    frames.append(pd.DataFrame({
        "user_id": logon["user"].astype(str),
        "dt": logon["dt"],
        "action": "login",
        "resource": "res_login",
        "is_sensitive": 0,
    }))

    # ---- file.csv：文件访问（含敏感资源标记）----
    # 只读 3 列：r4.2 的 content 列是随机文本，占了 190MB 中的绝大部分
    file_df = _read_csvs(cert_dir, "file", usecols=("date", "user", "filename"))
    file_df["dt"] = _to_datetime(file_df["date"])
    file_df["is_sensitive"] = _mark_sensitive(file_df)
    frames.append(pd.DataFrame({
        "user_id": file_df["user"].astype(str),
        "dt": file_df["dt"],
        "action": "file_read",
        "resource": file_df["filename"].astype(str),
        "is_sensitive": file_df["is_sensitive"],
    }))
    n_sens_file = int(file_df["is_sensitive"].sum())

    # ---- device.csv：U 盘接入，按导出类行为计（外带信号）----
    try:
        device = _read_csvs(cert_dir, "device")
        device["dt"] = _to_datetime(device["date"])
        device = device[device["activity"].str.lower().str.startswith("connect")]
        frames.append(pd.DataFrame({
            "user_id": device["user"].astype(str),
            "dt": device["dt"],
            "action": "file_export",
            "resource": "res_usb",
            "is_sensitive": 1,
        }))
    except FileNotFoundError:
        print("  [提示] 未找到 device.csv，跳过 U 盘行为")

    # ---- email.csv：带附件的邮件算一次外发 ----
    try:
        email = _read_csvs(cert_dir, "email", usecols=("date", "user", "attachments"))
        email["dt"] = _to_datetime(email["date"])
        email = email[pd.to_numeric(email.get("attachments"), errors="coerce").fillna(0) > 0]
        frames.append(pd.DataFrame({
            "user_id": email["user"].astype(str),
            "dt": email["dt"],
            "action": "file_export",
            "resource": "res_mail",
            "is_sensitive": 1,
        }))
    except FileNotFoundError:
        print("  [提示] 未找到 email.csv，跳过邮件外发")

    logs = pd.concat(frames, ignore_index=True)
    logs = logs.dropna(subset=["dt"]).rename(columns={"dt": "date"})
    logs["hour"] = logs["date"].dt.hour
    logs["date"] = logs["date"].dt.normalize()
    logs["action"] = logs["action"].astype(str)

    insiders = load_insiders(cert_dir)
    logs["true_label"] = logs["user_id"].isin(insiders).astype(int)

    # 命令操作：CERT r4.2 无命令行日志，用 0 补（F5 在真实数据上恒为 0）
    print(f"  读入日志 {len(logs)} 条，用户 {logs.user_id.nunique()} 个，"
          f"内鬼 {len(insiders)} 个，敏感文件访问 {n_sens_file} 条"
          f"（口径 {_mode()}）")

    return logs.sort_values(["user_id", "date"]).reset_index(drop=True)


if __name__ == "__main__":
    from config import CERT_DIR
    df = load_cert_logs(CERT_DIR)
    print(df.head())
    print(df.groupby("action").size())