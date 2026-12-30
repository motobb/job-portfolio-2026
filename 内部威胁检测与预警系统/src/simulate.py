# -*- coding: utf-8 -*-
"""模拟行为日志生成（链路验证用，正式实验请接 CERT r4.2）。

为什么要做得「脏」一点：
  如果内鬼行为做得夸张、正常员工又永远规规矩矩，三个模型都能拿满分，
  这种数据不能用来检验算法，答辩时也站不住。真实场景里有三类干扰：
    ① 正常员工也有「赶工期」的日子：批量看文件、批量导报表、加班到深夜；
    ② 有人天生作息偏晚（夜班/远程），其夜间活动属于个人正常基线；
    ③ 内鬼不是一上来就大规模外带，而是逐步加量，且有的走「低慢」路线。

因此本模块给每个用户配了个人风格（活跃强度、作息、赶工期频率），
内鬼异常强度随时间线性爬升，并分三种画像：
  loud  —— 大批量导出（最容易被抓到）
  mixed —— 导出 + 敏感资源混合（中等）
  slow  —— 低慢型，只小幅增加敏感访问（最难抓，可能进不了前三）

正式实验时用 src/cert_loader.py 读 CERT r4.2，本模块可以不用。
"""

import numpy as np
import pandas as pd

# 资源池：is_sensitive 的资源在生成时按概率标记
RESOURCE_POOL = [
    "res_doc", "res_finance", "res_hr", "res_code", "res_db",
    "res_report", "res_design", "res_server", "res_mail",
    "res_backup", "res_contract", "res_source", "res_log",
]

INSIDER_PROFILES = ["loud", "mixed", "slow"]


def generate_logs(
    n_users: int = 60,
    n_days: int = 60,
    insider_rate: float = 0.05,
    start: str = "2026-03-01",
    seed: int = 42,
) -> pd.DataFrame:
    """生成模拟日志。

    返回列：user_id, date, hour, action, resource, is_sensitive, true_label
      action 取值：login / login_fail / file_read / file_export / command
      true_label：用户级标签，1 = 内鬼（仅用于评估，不参与训练）
    """
    rng = np.random.default_rng(seed)
    users = [f"U{i:03d}" for i in range(1, n_users + 1)]
    n_insiders = max(1, int(round(n_users * insider_rate)))
    insiders = rng.choice(users, size=n_insiders, replace=False).tolist()

    days = pd.date_range(start, periods=n_days, freq="D")
    anomaly_start = n_days - 14          # 最后 14 天进入异常期，强度线性爬升

    # ---- 每个用户的个人风格（决定正常行为的分布，也决定基线）----
    style = {}
    for uid in users:
        style[uid] = {
            "home_pool": rng.choice(RESOURCE_POOL,
                                    size=int(rng.integers(5, 11)),
                                    replace=False).tolist(),
            "intensity": float(rng.uniform(0.7, 1.6)),     # 有人活多有人活少
            "night_owl": bool(rng.random() < 0.10),        # 10% 的人作息偏晚
            "crunch_p": float(rng.uniform(0.04, 0.12)),    # 赶工期/突击日的概率
            "weekend_p": float(rng.uniform(0.05, 0.30)),   # 周末加班的概率
        }
    profile_of = {uid: INSIDER_PROFILES[i % len(INSIDER_PROFILES)]
                  for i, uid in enumerate(insiders)}

    rows = []
    for uid in users:
        s = style[uid]
        profile = profile_of.get(uid)
        base_pool = s["home_pool"]

        for d_idx, d in enumerate(days):
            is_workday = d.weekday() < 5
            # 周末是否有人上班（正常行为，不是异常）
            if not is_workday and rng.random() > s["weekend_p"]:
                active_today = False
            else:
                active_today = True

            # 赶工期日：量级抬升但资源不出圈，属于正常波动
            crunch = active_today and rng.random() < s["crunch_p"]
            crunch_k = float(rng.uniform(1.6, 2.6)) if crunch else 1.0

            # 内鬼异常强度：0→1 线性爬升（不是突然爆发）
            if profile and d_idx >= anomaly_start:
                progress = (d_idx - anomaly_start + 1) / (n_days - anomaly_start)
                alpha = 0.35 + 0.65 * progress
            else:
                alpha = 0.0

            # 作息：夜猫子多数活动在晚间，普通人集中在白天
            if s["night_owl"]:
                base_hours = [9, 11, 14, 16, 19, 21, 22, 23]
            else:
                base_hours = [8, 9, 10, 11, 13, 14, 15, 16, 17]

            night_extra = 0.0
            if profile in ("loud", "mixed"):
                night_extra = 0.45 * alpha        # 外带常在非工作时间做
            elif profile == "slow":
                night_extra = 0.12 * alpha

            # ---- 登录 ----
            if active_today:
                n_login = int(rng.integers(1, 3))
            else:
                n_login = 0
            for _ in range(n_login):
                hour = int(rng.choice(base_hours))
                if rng.random() < night_extra:
                    hour = int(rng.integers(0, 7))
                rows.append([uid, d, hour, "login", "res_login", 0])

            # ---- 登录失败（少数内鬼在试探他人账号）----
            fail_p = 0.03
            if profile in ("loud", "mixed"):
                fail_p += 0.25 * alpha
            elif profile == "slow":
                fail_p += 0.05 * alpha
            if rng.random() < fail_p:
                rows.append([uid, d, int(rng.integers(0, 24)), "login_fail",
                             "res_login", 0])

            # ---- 文件访问 ----
            if active_today:
                n_read = int(rng.integers(2, 8) * s["intensity"] * crunch_k)
                n_read = max(1, n_read)
            else:
                n_read = 0
            if profile == "loud":
                n_read += int(rng.integers(6, 14) * alpha)
            elif profile == "mixed":
                n_read += int(rng.integers(3, 8) * alpha)
            elif profile == "slow":
                n_read += int(rng.integers(0, 3) * alpha)

            for _ in range(n_read):
                # 内鬼会翻平时不碰的资源；正常人赶工期时也会跨资源找材料
                out_pool_p = 0.35
                if profile and alpha > 0:
                    out_pool_p = 0.35 + 0.30 * alpha
                elif crunch:
                    out_pool_p = 0.25
                else:
                    out_pool_p = 0.08
                if rng.random() < out_pool_p:
                    res = str(rng.choice(RESOURCE_POOL))
                else:
                    res = str(rng.choice(base_pool))

                # 敏感资源概率：内鬼抬升；赶工期的正常员工也会碰到一些
                sens_p = 0.12 + (0.12 if crunch else 0.0)
                if profile == "loud":
                    sens_p += 0.22 * alpha
                elif profile == "mixed":
                    sens_p += 0.28 * alpha
                elif profile == "slow":
                    sens_p += 0.10 * alpha
                sens = 1 if rng.random() < sens_p else 0

                hour = int(rng.choice(base_hours)) if active_today \
                    else int(rng.integers(9, 18))
                if rng.random() < night_extra:
                    hour = int(rng.integers(0, 7))
                rows.append([uid, d, hour, "file_read", res, sens])

            # ---- 文件导出（数据外带信号）----
            n_export = 0
            if active_today:
                n_export = 1 if rng.random() < 0.10 * s["intensity"] else 0
                if crunch and rng.random() < 0.45:
                    n_export += int(rng.integers(1, 4))     # 赶工期批量导报表
            if profile == "loud":
                n_export += int(rng.integers(3, 9) * alpha)
            elif profile == "mixed":
                n_export += int(rng.integers(1, 4) * alpha)
            elif profile == "slow":
                n_export += int(rng.integers(0, 2) * alpha)
            for _ in range(n_export):
                hour = int(rng.choice(base_hours))
                if rng.random() < night_extra:
                    hour = int(rng.integers(0, 7))
                rows.append([uid, d, hour, "file_export", "res_export", 1])

            # ---- 命令操作 ----
            if active_today:
                n_cmd = int(rng.integers(0, 5) * s["intensity"])
                for _ in range(n_cmd):
                    rows.append([uid, d, int(rng.choice(base_hours)),
                                 "command", "res_cmd", 0])

    df = pd.DataFrame(
        rows, columns=["user_id", "date", "hour", "action", "resource", "is_sensitive"]
    )
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    df["true_label"] = df["user_id"].isin(insiders).astype(int)
    return df.sort_values(["user_id", "date"]).reset_index(drop=True)


if __name__ == "__main__":
    logs = generate_logs()
    print(f"模拟日志：{len(logs)} 条，用户 {logs.user_id.nunique()} 个，"
          f"覆盖 {logs.date.nunique()} 天")
    ins = sorted(logs[logs.true_label == 1].user_id.unique())
    print(f"内鬼用户：{ins}")
    cnt = logs.groupby("user_id").size()
    print(f"人均日志 {cnt.mean():.0f} 条，最少 {cnt.min()} 条，最多 {cnt.max()} 条")
    print(logs.head())
