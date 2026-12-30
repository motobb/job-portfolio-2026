# -*- coding: utf-8 -*-
"""用户 × 天 粒度的 14 项三维特征提取。

三个维度（与开题 PPT、特征设计清单口径一致）：
  频次维度  F1-F6
  时间维度  F7-F10
  资源维度  F11-F14

粒度说明（重要）：
  骨架代码 step1/step2 是「每个用户一行」，本模块改成「用户 × 天一行」——
  一天一行才叫「行为画像」，才能看趋势、才能对每天的新日志打分，
  也才符合系统的每日运行方式。
"""

import numpy as np
import pandas as pd

FEATURE_COLUMNS = [
    # 频次维度
    "F1_login_count",         # 当日登录次数
    "F2_login_fail_count",    # 当日登录失败次数
    "F3_file_read_count",     # 当日文件访问次数
    "F4_file_export_count",   # 当日文件导出次数
    "F5_command_count",       # 当日命令操作次数
    "F6_sensitive_count",     # 当日敏感活动次数（导出 + 失败 + 敏感访问）
    # 时间维度
    "F7_avg_login_hour",      # 当日平均登录时段
    "F8_offhour_ratio",       # 非工作时间活动占比
    "F9_hour_std",            # 操作时间波动（小时标准差）
    "F10_active_days_7d",     # 近 7 日活跃天数
    # 资源维度
    "F11_sensitive_access",   # 当日敏感资源访问次数
    "F12_unique_resources",   # 当日访问的不同资源数
    "F13_resource_rate",      # 资源接触率（不同资源数 / 近 7 日活跃天数）
    "F14_sensitive_ratio",    # 敏感资源占比（敏感访问 / 文件访问）
]

FEATURE_CN = {
    "F1_login_count": "登录次数",
    "F2_login_fail_count": "登录失败次数",
    "F3_file_read_count": "文件访问次数",
    "F4_file_export_count": "文件导出次数",
    "F5_command_count": "命令操作次数",
    "F6_sensitive_count": "敏感活动次数",
    "F7_avg_login_hour": "平均登录时段",
    "F8_offhour_ratio": "非工作时间占比",
    "F9_hour_std": "操作时间波动",
    "F10_active_days_7d": "近7日活跃天数",
    "F11_sensitive_access": "敏感资源访问",
    "F12_unique_resources": "访问资源数",
    "F13_resource_rate": "资源接触率",
    "F14_sensitive_ratio": "敏感资源占比",
}

FEATURE_DIMENSION = {
    **{c: "频次维度" for c in FEATURE_COLUMNS[:6]},
    **{c: "时间维度" for c in FEATURE_COLUMNS[6:10]},
    **{c: "资源维度" for c in FEATURE_COLUMNS[10:]},
}

KEY = ["user_id", "date"]
HOUR_FALLBACK = 9.0     # 从未登录过的用户，平均登录时段缺省按上班时间


def extract_daily_features(log_df: pd.DataFrame) -> pd.DataFrame:
    """从行为日志算出「用户 × 天」的 14 维特征表。

    参数
      log_df: 至少含 user_id / date / hour / action / resource / is_sensitive

    返回
      DataFrame，索引为 MultiIndex(user_id, date)，列见 FEATURE_COLUMNS
    """
    df = log_df.copy()
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()
    if "hour" not in df.columns:
        raise ValueError("日志缺少 hour 列，请先补出操作小时（0-23）")
    df["hour"] = df["hour"].astype(int)
    if "is_sensitive" not in df.columns:
        df["is_sensitive"] = 0

    idx = df.groupby(KEY).size().index          # 所有「有活动」的用户-日
    f = pd.DataFrame(index=idx)

    def count_actions(actions):
        sub = df[df["action"].isin(actions)]
        return sub.groupby(KEY).size().reindex(idx, fill_value=0)

    # ---------------- 频次维度 F1-F6 ----------------
    f["F1_login_count"] = count_actions(["login"])
    f["F2_login_fail_count"] = count_actions(["login_fail"])
    f["F3_file_read_count"] = count_actions(["file_read"])
    f["F4_file_export_count"] = count_actions(["file_export"])
    f["F5_command_count"] = count_actions(["command"])
    sensitive_mask = (df["action"].isin(["file_export", "login_fail"])) | (df["is_sensitive"] == 1)
    f["F6_sensitive_count"] = (
        df[sensitive_mask].groupby(KEY).size().reindex(idx, fill_value=0)
    )

    # ---------------- 时间维度 F7-F10 ----------------
    login = df[df["action"] == "login"]
    avg_hour = login.groupby(KEY)["hour"].mean().reindex(idx)
    user_avg_hour = df.groupby("user_id")["hour"].mean()
    avg_hour = avg_hour.fillna(pd.Series(idx.get_level_values("user_id"), index=idx).map(user_avg_hour))
    f["F7_avg_login_hour"] = avg_hour.fillna(HOUR_FALLBACK)

    weekday = df["date"].dt.day_of_week
    offhour = (df["hour"] < 8) | (df["hour"] >= 18) | (weekday >= 5)
    f["F8_offhour_ratio"] = offhour.groupby([df["user_id"], df["date"]]).mean().reindex(idx).fillna(0)

    f["F9_hour_std"] = df.groupby(KEY)["hour"].std().reindex(idx).fillna(0)

    # F10 近 7 日活跃天数：把「有活动」摊成 user × date 的 0/1 矩阵再滚动求和
    all_dates = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    active = pd.Series(1.0, index=idx)
    matrix = active.unstack(fill_value=0.0).reindex(columns=all_dates, fill_value=0.0)
    roll = matrix.T.rolling(window=7, min_periods=1).sum().T     # 沿时间轴滚动
    f["F10_active_days_7d"] = roll.stack().reindex(idx).fillna(1.0)

    # ---------------- 资源维度 F11-F14 ----------------
    sens = df[df["is_sensitive"] == 1]
    f["F11_sensitive_access"] = sens.groupby(KEY).size().reindex(idx, fill_value=0)
    f["F12_unique_resources"] = df.groupby(KEY)["resource"].nunique().reindex(idx, fill_value=0)

    f["F13_resource_rate"] = f["F12_unique_resources"] / f["F10_active_days_7d"].clip(lower=1)
    f["F14_sensitive_ratio"] = f["F11_sensitive_access"] / f["F3_file_read_count"].replace(0, 1)

    f = f[FEATURE_COLUMNS].astype(float).fillna(0.0)
    f.index.names = ["user_id", "date"]
    return f


def to_flat(feats: pd.DataFrame) -> pd.DataFrame:
    """把多级索引的特征表拍平成带 user_id / date 两列的表，方便入库和展示。"""
    out = feats.reset_index()
    out["date"] = pd.to_datetime(out["date"]).dt.strftime("%Y-%m-%d")
    return out


if __name__ == "__main__":
    from src.simulate import generate_logs

    logs = generate_logs()
    feats = extract_daily_features(logs)
    print(f"特征表：{feats.shape[0]} 行（用户×天），{feats.shape[1]} 列")
    print(feats.head(3).round(2).to_string())
    print("\n各维度均值（异常期 vs 正常期对照）：")
    abnormal_dates = sorted(logs["date"].unique())[-10:]
    flag = feats.index.get_level_values("date").isin(abnormal_dates)
    print(pd.DataFrame({
        "正常期": feats[~flag].mean(),
        "异常期": feats[flag].mean(),
    }).round(2).to_string())