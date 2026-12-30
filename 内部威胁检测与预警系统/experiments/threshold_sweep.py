# -*- coding: utf-8 -*-
"""E4 阈值敏感性扫描：不同分位数阈值下的告警量与命中率。

只读 daily_scores / users，不重训模型。输出 experiments/threshold_sweep.csv。
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE))

DB = BASE / "data" / "insider.db"
OUT = BASE / "experiments" / "threshold_sweep.csv"

# (high_q, medium_q) 网格：本文采用 (0.99, 0.95)
GRID = [
    (0.995, 0.98),
    (0.99, 0.95),
    (0.98, 0.92),
    (0.97, 0.90),
    (0.95, 0.85),
    (0.93, 0.80),
]


def streak_alerts(df: pd.DataFrame, streak_days: int = 2) -> pd.DataFrame:
    """与 warn.build_alert_rows 同口径：同一用户连续触达算一段，孤立单日中危抑制。"""
    df = df.sort_values(["user_id", "date"]).reset_index(drop=True)
    out = []
    for uid, g in df.groupby("user_id"):
        g = g.reset_index(drop=True)
        is_alert = g["level"].isin(["high", "medium"]).values
        levels = g["level"].values
        dates = g["date"].values
        i = 0
        n = len(g)
        while i < n:
            if not is_alert[i]:
                i += 1
                continue
            j = i
            # 必须与 warn.build_alert_rows 同口径：除了「下一行也触达」，
            # 还要求日期真的相邻。用户某几天没有日志时，表里没有对应行，
            # 只看相邻行会把隔了几天的两次触达错并成一段 → 段数系统性偏小。
            while (j + 1 < n and is_alert[j + 1]
                   and (g["date"].iloc[j + 1] - g["date"].iloc[j]).days == 1):
                j += 1
            seg_levels = levels[i : j + 1]
            days = j - i + 1
            has_high = bool((seg_levels == "high").any())
            only_medium = (not has_high) and bool((seg_levels == "medium").any())
            # 孤立单日中危：噪声抑制
            if only_medium and days < streak_days:
                i = j + 1
                continue
            out.append(
                {
                    "user_id": uid,
                    "date": dates[i],
                    "level": "high" if has_high else "medium",
                    "days": days,
                }
            )
            i = j + 1
    return pd.DataFrame(out)


def main():
    con = __import__("sqlite3").connect(str(DB))
    scores = pd.read_sql("select date, user_id, score, phase from daily_scores", con)
    users = pd.read_sql("select user_id, true_label from users", con)
    con.close()

    scores["date"] = pd.to_datetime(scores["date"])
    users_true = users.set_index("user_id")["true_label"]

    train = scores[scores["phase"] == "train"]["score"].values
    detect = scores[scores["phase"] == "detect"].copy()
    n_detect_days = detect["date"].nunique()
    n_insider = int(users["true_label"].sum())

    # 用户级：检测期单日峰值（主口径）
    user_peak = detect.groupby("user_id")["score"].max().reset_index()
    user_peak["true_label"] = user_peak["user_id"].map(users_true).fillna(0).astype(int)
    user_peak = user_peak.sort_values("score", ascending=False).reset_index(drop=True)
    top70 = user_peak.head(70)["true_label"].sum()

    rows = []
    for high_q, med_q in GRID:
        high_th = float(np.quantile(train, high_q))
        med_th = float(np.quantile(train, med_q))
        lv = np.where(detect["score"].values >= high_th, "high",
                      np.where(detect["score"].values >= med_th, "medium", "low"))
        d = detect[["date", "user_id"]].copy()
        d["level"] = lv
        alerts = streak_alerts(d, streak_days=2)

        n_alerts = len(alerts)
        alerted_users = alerts["user_id"].unique() if n_alerts else np.array([])
        n_users_alerted = len(alerted_users)
        n_high = int((alerts["level"] == "high").sum()) if n_alerts else 0
        n_med = int((alerts["level"] == "medium").sum()) if n_alerts else 0
        # 告警用户中的真内鬼（按人去重，不按告警段累加）
        hit_users = (
            int(pd.Series(alerted_users).map(users_true).fillna(0).sum())
            if n_users_alerted
            else 0
        )

        rows.append(
            {
                "高危分位": high_q,
                "中危分位": med_q,
                "高危阈值": round(high_th, 4),
                "中危阈值": round(med_th, 4),
                "告警段总数": n_alerts,
                "高危段": n_high,
                "中危段": n_med,
                "日均告警段": round(n_alerts / max(n_detect_days, 1), 2),
                "告警用户数": n_users_alerted,
                "告警命中内鬼数": hit_users,
                "告警精确率": round(hit_users / max(n_users_alerted, 1), 4),
                "内鬼召回率": round(hit_users / max(n_insider, 1), 4),
                "Recall@70": int(top70),
            }
        )

    df = pd.DataFrame(rows)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(df.to_string(index=False))
    print(f"\n检测期天数={n_detect_days}，内鬼={n_insider}，Recall@70={top70}/{n_insider}")
    print(f"已存：{OUT}")


if __name__ == "__main__":
    main()
