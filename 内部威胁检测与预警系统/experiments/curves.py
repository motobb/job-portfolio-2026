# -*- coding: utf-8 -*-
"""实验图表导出：论文第 6 章的三张图。

    图 1  三算法 + 集成的 PR 曲线（不平衡数据下最直观的对比）
    图 2  内鬼 / 正常用户的综合分分布（看可分性）
    图 3  三个内鬼的综合分时间线（看异常期是否被识别出来）

运行：
    cd D:\\毕业论文平台
    python experiments/curves.py

产出（experiments/figures/）：
    pr_curves.png / risk_distribution.png / score_timeline.png
中文显示依赖系统字体（Microsoft YaHei / SimHei），Windows 本机直接可出。
"""

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import config
from src.features import FEATURE_COLUMNS, extract_daily_features
from src.models import ECDFNormalizer, make_detectors
from src.pipeline import load_logs, split_dates

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

FIG_DIR = BASE / "experiments" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

MODEL_STYLE = {
    "iforest":      ("孤立森林", "#063F98", "-"),
    "lof":          ("LOF", "#B45309", "-"),
    "autoencoder":  ("自编码器", "#1D9E75", "-"),
    "ensemble":     ("集成（三者均值）", "#B3261E", "-"),
}


def prepare():
    """与 run_daily / ablation 同口径的数据准备。"""
    logs = load_logs()
    feats = extract_daily_features(logs)
    train_dates, detect_dates = split_dates(
        logs["date"], config.TRAIN_RATIO, getattr(config, "TRAIN_END_DATE", None))
    train_mask = feats.index.get_level_values("date").isin(train_dates)
    train_feats = feats[train_mask]
    counts = train_feats.groupby(level="user_id").size()
    keep = counts[counts >= config.MIN_TRAIN_DAYS].index
    train_feats = train_feats[train_feats.index.get_level_values("user_id").isin(keep)]
    detect_feats = feats[feats.index.get_level_values("date").isin(detect_dates)]
    users = logs.groupby("user_id")["true_label"].max().reset_index()
    return logs, train_feats, detect_feats, users


def score_all(train_feats, detect_feats):
    """返回 {模型: (检测期逐日归一化分)}。"""
    scaler = StandardScaler()
    Xtr = scaler.fit_transform(train_feats[FEATURE_COLUMNS].values)
    Xde = scaler.transform(detect_feats[FEATURE_COLUMNS].values)
    out, norms = {}, []
    for key, det in make_detectors(config.CONTAMINATION).items():
        det.fit(Xtr)
        norm = ECDFNormalizer(det.raw_score(Xtr)).transform(det.raw_score(Xde))
        out[key] = norm
        norms.append(norm)
    out["ensemble"] = np.mean(norms, axis=0)
    return out


def fig_pr_curves(detect_feats, users, scores):
    """图 1：用户级 PR 曲线。"""
    user_true = users.set_index("user_id")["true_label"]
    idx = detect_feats.index.to_frame(index=False)
    fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=150)
    for key, norm in scores.items():
        df = idx.copy()
        df["s"] = norm
        agg = df.groupby("user_id")["s"].max().reset_index()
        agg["y"] = agg["user_id"].map(user_true).fillna(0).astype(int)
        p, r, _ = precision_recall_curve(agg["y"], agg["s"])
        ap = average_precision_score(agg["y"], agg["s"])
        label, color, ls = MODEL_STYLE[key]
        ax.plot(r, p, color=color, linestyle=ls, linewidth=1.8,
                label=f"{label}（AP={ap:.3f}）")
    ax.set_xlabel("召回率 Recall")
    ax.set_ylabel("精确率 Precision")
    ax.set_title("三算法与集成的 PR 曲线（用户级）", fontsize=12)
    ax.set_xlim(0, 1.0)
    ax.set_ylim(0, 1.02)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=9)
    fig.tight_layout()
    path = FIG_DIR / "pr_curves.png"
    fig.savefig(path)
    plt.close(fig)
    print(f"  图 1 已保存：{path}")


def fig_risk_distribution(detect_feats, users, scores):
    """图 2：内鬼 vs 正常用户的综合分分布。"""
    user_true = users.set_index("user_id")["true_label"]
    idx = detect_feats.index.to_frame(index=False)
    df = idx.copy()
    df["s"] = scores["ensemble"]
    agg = df.groupby("user_id")["s"].max().reset_index()
    agg["y"] = agg["user_id"].map(user_true).fillna(0).astype(int)

    fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=150)
    bins = np.linspace(0, 1, 21)
    ax.hist(agg.loc[agg["y"] == 0, "s"], bins=bins, alpha=0.75,
            color="#85B7EB", label="正常用户", edgecolor="white")
    ax.hist(agg.loc[agg["y"] == 1, "s"], bins=bins, alpha=0.85,
            color="#B3261E", label="内鬼", edgecolor="white")
    ax.set_xlabel("检测期最大综合分")
    ax.set_ylabel("用户数")
    ax.set_title("内鬼与正常用户的综合分分布", fontsize=12)
    ax.legend(fontsize=9)
    ax.grid(alpha=0.2, axis="y")
    fig.tight_layout()
    path = FIG_DIR / "risk_distribution.png"
    fig.savefig(path)
    plt.close(fig)
    print(f"  图 2 已保存：{path}")


def fig_score_timeline(detect_feats, users, scores, top_n=3):
    """图 3：内鬼用户的综合分时间线。"""
    idx = detect_feats.index.to_frame(index=False)
    df = idx.copy()
    df["s"] = scores["ensemble"]
    insiders = users.loc[users["true_label"] == 1, "user_id"].tolist()[:top_n]

    fig, ax = plt.subplots(figsize=(7.2, 4.2), dpi=150)
    colors = ["#B3261E", "#063F98", "#1D9E75"]
    for i, uid in enumerate(insiders):
        sub = df[df["user_id"] == uid].sort_values("date")
        ax.plot(sub["date"], sub["s"], marker="o", markersize=3.5,
                linewidth=1.6, color=colors[i % len(colors)], label=uid)
    ax.set_xlabel("日期")
    ax.set_ylabel("综合分")
    ax.set_title("内鬼用户的综合分时间线（检测期）", fontsize=12)
    ax.set_ylim(0, 1.05)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=9)
    fig.autofmt_xdate()
    fig.tight_layout()
    path = FIG_DIR / "score_timeline.png"
    fig.savefig(path)
    plt.close(fig)
    print(f"  图 3 已保存：{path}")


def main():
    print("准备数据（与每日流水线同口径）...")
    logs, train_feats, detect_feats, users = prepare()
    print(f"  训练期 {len(train_feats)} 条 / 检测期 {len(detect_feats)} 条")
    scores = score_all(train_feats, detect_feats)
    print("绘图中...")
    fig_pr_curves(detect_feats, users, scores)
    fig_risk_distribution(detect_feats, users, scores)
    fig_score_timeline(detect_feats, users, scores)
    print(f"\n全部完成，图片在 {FIG_DIR}")


if __name__ == "__main__":
    main()
