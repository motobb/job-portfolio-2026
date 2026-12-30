# -*- coding: utf-8 -*-
"""消融实验：14 项特征到底哪几项在起作用？

对应论文第 6 章「特征贡献消融分析」（也是开题 PPT 里 Q1 的实证回答：
「哪些行为特征最具判别力？」）。

做法：
  固定训练/检测划分和三个算法，只改特征子集：
    ① 全量 14 项（基线）
    ② 逐项去掉（-F1 ~ -F14，共 14 组）→ 看单项贡献
    ③ 逐维度去掉（-频次 / -时间 / -资源，共 3 组）→ 看维度贡献
  每组都跑三个单模型 + 三者均值（集成），输出 PR-AUC / F1 / Recall@K。

运行：
    cd D:\\毕业论文平台
    python experiments/ablation.py              # 默认模拟数据
    python experiments/ablation.py --csv        # 只出 CSV 不打印表

产出：
    experiments/ablation_results.csv
论文引用方式：
    「去掉 F4（文件导出）后综合分 PR-AUC 从 x.xxxx 降到 y.yyyy（-z.zz%），
     是单项贡献最大的特征」——把表里前 3 名写进正文即可。
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import config
from src.evaluate import evaluate_user_level
from src.features import FEATURE_COLUMNS, FEATURE_DIMENSION, extract_daily_features
from src.models import ECDFNormalizer, make_detectors
from src.pipeline import load_logs, split_dates


def build_subsets():
    """返回 (子集名, 列列表) 的有序列表。"""
    subsets = [("全量 14 项（基线）", list(FEATURE_COLUMNS))]
    for c in FEATURE_COLUMNS:
        subsets.append((f"去掉 {c}", [x for x in FEATURE_COLUMNS if x != c]))
    dims = sorted(set(FEATURE_DIMENSION.values()))
    for d in dims:
        cols = [x for x in FEATURE_COLUMNS if FEATURE_DIMENSION[x] != d]
        subsets.append((f"去掉维度：{d}", cols))
    return subsets


def eval_subset(train_feats, detect_feats, users, cols, contamination, seed=42,
                lof_cache=None):
    """对一个特征子集训练三模型 + 集成，返回 {模型名: metrics}。

    lof_cache：可选 dict。LOF 是确定性算法（不随种子变化），
    多种子消融时把每个特征子集的 LOF 归一化分缓存进去，后续种子直接复用，
    可省掉约 1/3 的训练开销。缓存键为 tuple(cols)。
    """
    scaler = StandardScaler()
    Xtr = scaler.fit_transform(train_feats[cols].values)
    Xde = scaler.transform(detect_feats[cols].values)

    # 检测期每条记录的用户/日期，用于聚合成用户级
    detect_idx = detect_feats.index.to_frame(index=False)
    users_true = users.set_index("user_id")["true_label"]

    out = {}
    norm_scores = []
    # LOF 必须抽样时才抽（config.LOF_FIT_SAMPLES=0 表示全量），否则会跑几小时
    rng = np.random.RandomState(seed)
    cap = int(getattr(config, "LOF_FIT_SAMPLES", 0) or 0)
    cache_key = tuple(cols)
    for name, det in make_detectors(contamination, seed=seed).items():
        # ---- LOF 走缓存：确定性结果算一次就够 ----
        if name == "lof" and lof_cache is not None and cache_key in lof_cache:
            norm, out[name] = lof_cache[cache_key]
            norm_scores.append(norm)
            continue

        X_fit = Xtr
        if name == "lof" and cap and len(Xtr) > cap:
            X_fit = Xtr[rng.choice(len(Xtr), cap, replace=False)]
        det.fit(X_fit)
        raw_tr = det.raw_score(X_fit)
        raw_de = det.raw_score(Xde)
        normalizer = ECDFNormalizer(raw_tr)
        norm = normalizer.transform(raw_de)
        norm_scores.append(norm)

        df = detect_idx.copy()
        df["max_score"] = norm
        agg = df.groupby("user_id")["max_score"].max().reset_index()
        agg["true_label"] = agg["user_id"].map(users_true).fillna(0).astype(int)
        out[name] = evaluate_user_level(agg)
        if name == "lof" and lof_cache is not None:
            lof_cache[cache_key] = (norm, out[name])

    # 集成：三模型归一化分的均值（与系统综合分口径一致）
    ens = np.mean(norm_scores, axis=0)
    df = detect_idx.copy()
    df["max_score"] = ens
    agg = df.groupby("user_id")["max_score"].max().reset_index()
    agg["true_label"] = agg["user_id"].map(users_true).fillna(0).astype(int)
    out["集成（三者均值）"] = evaluate_user_level(agg)
    return out


MODEL_CN = {"iforest": "孤立森林", "lof": "LOF", "autoencoder": "自编码器",
            "集成（三者均值）": "集成（三者均值）"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", action="store_true", help="只输出 CSV，不打印对比表")
    args = ap.parse_args()

    # ---- 数据准备（与 run_daily 同口径，必须带 TRAIN_END_DATE）----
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

    print(f"消融实验：训练期 {len(train_feats)} 条 / 检测期 {len(detect_feats)} 条，"
          f"内鬼 {int(users['true_label'].sum())} 人")

    # ---- 逐子集评估 ----
    subsets = build_subsets()
    rows = []
    for i, (name, cols) in enumerate(subsets, 1):
        res = eval_subset(train_feats, detect_feats, users, cols,
                          config.CONTAMINATION)
        for model_key, m in res.items():
            if "pr_auc" not in m:
                continue
            rows.append({
                "特征子集": name,
                "特征数": len(cols),
                "模型": MODEL_CN[model_key],
                "PR-AUC": m["pr_auc"],
                "F1": m["f1"],
                "Precision": m["precision"],
                f"Recall@{m['k']}": m["recall_at_k"],
            })
        print(f"  [{i}/{len(subsets)}] {name} 完成", flush=True)

    df = pd.DataFrame(rows)

    # 相对全量的 PR-AUC 变化（只看集成）
    base = df[(df["特征子集"] == "全量 14 项（基线）") &
              (df["模型"] == "集成（三者均值）")]["PR-AUC"].values[0]
    df["PR-AUC 变化"] = (df["PR-AUC"] - base).round(4)

    out_csv = BASE / "experiments" / "ablation_results.csv"
    out_csv.parent.mkdir(exist_ok=True)
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")
    print(f"\n结果已写入 {out_csv}")

    if args.csv:
        return

    # ---- 打印集成模型的对比表（论文表就用这张）----
    ens = df[df["模型"] == "集成（三者均值）"].copy()
    ens = ens.sort_values("PR-AUC", ascending=False)
    print("\n" + "=" * 78)
    print("消融对比（集成模型，按 PR-AUC 降序；基准 = 全量 14 项）")
    print("=" * 78)
    print(f"{'特征子集':<24}{'特征数':>6}{'PR-AUC':>9}{'Δ':>9}{'F1':>8}{'Recall@K':>10}")
    print("-" * 78)
    for _, r in ens.iterrows():
        delta = r["PR-AUC 变化"]
        d = "  —  " if abs(delta) < 1e-9 else f"{delta:+.4f}"
        kcol = [c for c in ens.columns if c.startswith("Recall@")][0]
        print(f"{r['特征子集']:<24}{r['特征数']:>6}{r['PR-AUC']:>9.4f}{d:>9}"
              f"{r['F1']:>8.4f}{r[kcol]:>10.4f}")

    # 三个单模型的全量基线，方便论文写「分算法对比」
    print("\n各模型全量 14 项基线：")
    for _, r in df[df["特征子集"] == "全量 14 项（基线）"].iterrows():
        kcol = [c for c in df.columns if c.startswith("Recall@")][0]
        print(f"  {r['模型']:<12} PR-AUC {r['PR-AUC']:.4f}  F1 {r['F1']:.4f}  "
              f"{kcol} {r[kcol]:.4f}")


if __name__ == "__main__":
    main()
