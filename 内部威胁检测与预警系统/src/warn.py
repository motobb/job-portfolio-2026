# -*- coding: utf-8 -*-
"""预警分级 + 命中特征解释。

两部分：
  1. 分级：按训练期综合分的分位数定阈值（95% → 中危，99% → 高危），
     不拍脑袋定绝对分数——换个数据集阈值自动跟着分布走。
  2. 命中特征：拿当天特征和个人基线比，算偏离倍数（z 分数），取前 3 个，
     回答「为什么判这个人异常」。这是「检测」到「预警」之间最关键的一步。
"""

import numpy as np
import pandas as pd

from src.features import FEATURE_CN, FEATURE_COLUMNS, FEATURE_DIMENSION

LEVEL_CN = {"high": "高危", "medium": "中危", "low": "低危"}
LEVEL_ORDER = {"high": 0, "medium": 1, "low": 2}


def compute_thresholds(train_scores, high_q=0.99, medium_q=0.95):
    """用训练期综合分的分位数定两条阈值线。"""
    s = np.asarray(train_scores, dtype=float)
    return float(np.quantile(s, high_q)), float(np.quantile(s, medium_q))


def grade_level(score, high_th, medium_th):
    if score >= high_th:
        return "high"
    if score >= medium_th:
        return "medium"
    return "low"


def explain_features(row: pd.Series, mean: pd.Series, std: pd.Series,
                     top_n=3, min_z=0.8):
    """找出当天偏离个人基线最多的特征。

    z = (当天值 - 个人均值) / 个人标准差
    只保留 z >= min_z 的（明显偏离的），按 z 降序取前 top_n 个。
    """
    values = row[FEATURE_COLUMNS].astype(float)
    m = mean[FEATURE_COLUMNS].astype(float)
    s = std[FEATURE_COLUMNS].astype(float).replace(0, np.nan)
    z = (values - m) / s
    z = z.replace([np.inf, -np.inf], np.nan).fillna(0.0)

    hits = z[z >= min_z].sort_values(ascending=False).head(top_n)
    out = []
    for code, zval in hits.items():
        out.append({
            "code": code,
            "name": FEATURE_CN[code],
            "dimension": FEATURE_DIMENSION[code],
            "value": round(float(values[code]), 2),
            "baseline": round(float(m[code]), 2),
            "z": round(float(zval), 2),
        })
    return out


def format_features(hits):
    """把命中特征压成一行字符串，入库和看板都用。"""
    if not hits:
        return "—"
    return "；".join(f"{h['name']} {h['value']}(基线{h['baseline']}, z={h['z']})" for h in hits)


def build_alert_rows(scores: pd.DataFrame, feats: pd.DataFrame, bundle,
                     high_th: float, medium_th: float, alert_levels=("high", "medium"),
                     streak_days: int = 1):
    """把打分结果转成预警记录（带连续天数合并）。

    合并规则（真实系统比「每天都报」更可信）：
      同一用户连续多天触达 alert_levels 算「一段异常期」，只报一次：
        - 期内出现过高危  → 报高危（单日即报，不等连续）；
        - 仅中危且连续天数 ≥ streak_days → 报中危；
        - 仅中危且只孤立 1 天（streak_days > 1 时）→ 当噪声抑制，不上报。
      记录取期内综合分最高那天，days = 该段连续天数。
    """
    # ---- 先整理按天的级别（能直接用向量化就用，避免 30 万行级别的 iterrows）----
    if not len(scores):
        return []
    if "level" in scores.columns:
        level_series = scores["level"].values
    else:
        level_series = np.where(
            scores["score"].values >= high_th, "high",
            np.where(scores["score"].values >= medium_th, "medium", "low"))
    day_df = pd.DataFrame({
        "user_id": scores.index.get_level_values("user_id"),
        "date": pd.to_datetime(scores.index.get_level_values("date")),
        "level": level_series,
        "score": scores["score"].values,
        "score_if": scores["score_if"].values,
        "score_lof": scores["score_lof"].values,
        "score_ae": scores["score_ae"].values,
    }).sort_values(["user_id", "date"]).reset_index(drop=True)

    # ---- 识别「连续触达」段：同用户、【日期相邻】且都达级别 ----
    day_df["is_alert"] = day_df["level"].isin(list(alert_levels))
    prev_alert = day_df.groupby("user_id")["is_alert"].shift(1).fillna(False).astype(bool)
    prev_date = day_df.groupby("user_id")["date"].shift(1)
    consecutive = ((day_df["date"] - prev_date).dt.days == 1)
    day_df["new_seg"] = day_df["is_alert"] & (~prev_alert | ~consecutive)
    day_df["seg_id"] = day_df["new_seg"].cumsum().where(day_df["is_alert"])

    rows = []
    for _, seg in day_df[day_df["is_alert"]].groupby("seg_id", sort=False):
        has_high = bool((seg["level"] == "high").any())
        if not has_high and len(seg) < streak_days:
            continue                          # 孤立单日中危：噪声，抑制
        peak = seg.loc[seg["score"].idxmax()]
        user_id = peak["user_id"]
        mean, std, _ = bundle.user_baseline(user_id)
        date_key = peak["date"]
        hits = explain_features(feats.loc[(user_id, date_key)], mean, std)
        rows.append({
            "date": date_key.strftime("%Y-%m-%d"),
            "user_id": user_id,
            "level": "high" if has_high else "medium",
            "score": round(float(peak["score"]), 3),
            "score_if": round(float(peak["score_if"]), 3),
            "score_lof": round(float(peak["score_lof"]), 3),
            "score_ae": round(float(peak["score_ae"]), 3),
            "features": format_features(hits),
            "feature_list": hits,
            "days": int(len(seg)),
        })
    return rows