# -*- coding: utf-8 -*-
"""检测效果评估：论文主指标 PR-AUC / F1 / Recall@K。

为什么不用准确率：内鬼占比不到万分之几，全判正常也有 99.99% 准确率，
指标虚高没有意义（PPT 里「评价指标」那段讲的就是这个）。

评估口径（用户级，业界常用）：
  用户分 = 该用户检测期内日分数的最大值
  用户标签 = 是否内鬼
  PR-AUC  : 不设阈值，看整体排序质量，对不平衡最敏感
  F1      : 用阈值切一刀后的综合效果
  Recall@K: 只看风险榜前 K 名能捞到多少内鬼，K = 内鬼总数 —— 安全运维真实用法
"""

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, f1_score, precision_score, recall_score

try:                                   # 读取用户级聚合口径
    import config
except ImportError:
    config = None


def _user_agg(detect: pd.DataFrame, value_col: str, mode: str = None,
              window: int = None) -> pd.Series:
    """把「用户×天」的分数聚合成「一个用户一个分」。

    mode="max"  ：检测期内单日最高分
    mode="roll" ：N 日滑动均值的峰值（默认，抗单日尖峰）
    """
    mode = mode or getattr(config, "USER_AGG", "max")
    window = int(window or getattr(config, "USER_AGG_WINDOW", 7))
    d = detect.sort_values(["user_id", "date"])
    if mode == "roll":
        # min_periods=1：检测期只有一两天的用户也算得出分，否则聚合后会出现 NaN
        roll = d.groupby("user_id")[value_col].transform(
            lambda s: s.rolling(window, min_periods=1).mean())
        return (d.assign(_agg=roll).groupby("user_id")["_agg"].max().fillna(0.0))
    return d.groupby("user_id")[value_col].max()


def user_level_scores(scores: pd.DataFrame, users: pd.DataFrame,
                      mode: str = None, window: int = None) -> pd.DataFrame:
    """把日粒度分数聚合成用户级（默认 7 日滑动均值的峰值）。"""
    detect = scores[scores["phase"] == "detect"].reset_index()
    agg = _user_agg(detect, "score", mode, window).rename("max_score").reset_index()
    out = agg.merge(users, on="user_id", how="left")
    out["true_label"] = out["true_label"].fillna(0).astype(int)
    return out.sort_values("max_score", ascending=False).reset_index(drop=True)


def user_level_from_column(detect: pd.DataFrame, users: pd.DataFrame, col: str,
                           mode: str = None, window: int = None) -> pd.DataFrame:
    """单模型评估用：拿某一列分数走同一套聚合，保证三模型可比。"""
    agg = _user_agg(detect, col, mode, window).rename("max_score").reset_index()
    out = agg.merge(users, on="user_id", how="left")
    out["true_label"] = out["true_label"].fillna(0).astype(int)
    return out.sort_values("max_score", ascending=False).reset_index(drop=True)


def evaluate_user_level(user_scores: pd.DataFrame, k=None) -> dict:
    y_true = user_scores["true_label"].values
    y_score = user_scores["max_score"].values
    n_pos = int(y_true.sum())
    if n_pos == 0:
        return {"note": "无正例，无法评估", "n_pos": 0}

    k = k or n_pos
    order = np.argsort(-y_score)
    top_k = order[:k]
    pred = np.zeros_like(y_true)
    pred[top_k] = 1

    return {
        "n_users": int(len(y_true)),
        "n_pos": n_pos,
        "pr_auc": round(float(average_precision_score(y_true, y_score)), 4),
        "f1": round(float(f1_score(y_true, pred, zero_division=0)), 4),
        "precision": round(float(precision_score(y_true, pred, zero_division=0)), 4),
        "recall_at_k": round(float(recall_score(y_true, pred, zero_division=0)), 4),
        "k": int(k),
        "caught": int(pred[y_true == 1].sum()),
    }


def print_report(tag: str, metrics: dict):
    print(f"\n[{tag}] 用户级评估（检测期）")
    if "note" in metrics:
        print(f"  {metrics['note']}")
        return
    print(f"  样本 {metrics['n_users']} 人，其中内鬼 {metrics['n_pos']} 人")
    print(f"  PR-AUC    : {metrics['pr_auc']:.4f}   ← 论文主指标（不平衡数据下最可信）")
    print(f"  F1        : {metrics['f1']:.4f}   (精确率 {metrics['precision']:.4f})")
    print(f"  Recall@{metrics['k']} : {metrics['recall_at_k']:.4f}   "
          f"（风险榜前 {metrics['k']} 名抓到 {metrics['caught']}/{metrics['n_pos']} 个内鬼）")