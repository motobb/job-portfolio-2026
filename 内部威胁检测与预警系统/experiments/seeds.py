# -*- coding: utf-8 -*-
"""多种子稳定性实验（论文第 6 章「结果稳定性」小节用）。

问题：主结果和消融表都只跑 1 次，±0.02 以内的差异分不清是噪声还是真效应
     （比如 F2 在 r4.2 上恒为 0，去掉后 PR-AUC 却显示 −0.0186，只能是波动）。
做法：同一切分、同一特征集，只换随机种子重跑 N 次（孤立森林与自编码器有随机性，
     LOF 本身确定性），报「均值 ± 标准差」。

用法：
    python experiments/seeds.py              # 默认 5 个种子（0-4）
    python experiments/seeds.py --seeds 8    # 8 个种子（0-7）
    python experiments/seeds.py --ablation   # 连消融表一起跑（约 2 小时，慎用）
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import config
from src.evaluate import evaluate_user_level, user_level_from_column, user_level_scores
from src.features import extract_daily_features
from src.models import train_bundle
from src.pipeline import load_logs, split_dates

MODEL_COLS = [("综合分（三模型均值）", None),
              ("孤立森林", "score_if"),
              ("LOF", "score_lof"),
              ("自编码器", "score_ae")]


def run_once(train_feats, detect_feats, users, seed):
    """跑一轮训练+评估，返回 {模型名: metrics}。"""
    bundle = train_bundle(train_feats, contamination=config.CONTAMINATION, seed=seed)
    scores = bundle.score_frame(pd.concat([train_feats, detect_feats]))
    detect_scores = scores[scores.index.get_level_values("date").isin(
        detect_feats.index.get_level_values("date").unique())]
    detect_scores = detect_scores.copy()
    detect_scores["phase"] = "detect"

    out = {}
    for name, col in MODEL_COLS:
        if col is None:
            us = user_level_scores(detect_scores, users)
        else:
            us = user_level_from_column(detect_scores, users, col)
        out[name] = evaluate_user_level(us)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=5, help="重复次数（种子 0..N-1）")
    ap.add_argument("--ablation", action="store_true",
                    help="连消融表一起跑（很慢，约 2 小时）")
    ap.add_argument("--ablation-only", action="store_true",
                    help="跳过主稳定性循环，只跑消融多种子（断点续跑）")
    args = ap.parse_args()

    t0 = time.time()
    logs = load_logs()
    feats = extract_daily_features(logs)
    train_dates, detect_dates = split_dates(
        logs["date"], config.TRAIN_RATIO, getattr(config, "TRAIN_END_DATE", None))
    train_mask = feats.index.get_level_values("date").isin(train_dates)
    train_feats = feats[train_mask]
    counts = train_feats.groupby(level="user_id").size()
    keep = counts[counts >= config.MIN_TRAIN_DAYS].index
    train_feats = train_feats[train_feats.index.get_level_values("user_id").isin(keep)]
    detect_feats = feats[~train_mask]
    users = logs.groupby("user_id")["true_label"].max().reset_index()

    n_insider = int(users["true_label"].sum())
    print(f"稳定性实验：{args.seeds} 个种子｜训练 {len(train_feats):,} 条 / "
          f"检测 {len(detect_feats):,} 条｜内鬼 {n_insider} 人")

    rows = []
    csv_path = BASE / "experiments" / "seeds_results.csv"
    if not args.ablation_only:
        for seed in range(args.seeds):
            res = run_once(train_feats, detect_feats, users, seed)
            for model, m in res.items():
                rows.append({"种子": seed, "模型": model,
                             "PR-AUC": m["pr_auc"], "F1": m["f1"],
                             f"Recall@{m['k']}": m["recall_at_k"]})
            pd.DataFrame(rows).to_csv(csv_path, index=False, encoding="utf-8-sig")
            print(f"  种子 {seed} 完成（{time.time()-t0:.0f}s）", flush=True)

        df = pd.DataFrame(rows)
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")

        print("\n" + "=" * 62)
        print(f"稳定性汇总（{args.seeds} 个种子，均值 ± 标准差）")
        print("=" * 62)
        summary = []
        for model, _ in MODEL_COLS:
            sub = df[df["模型"] == model]
            r = {"模型": model}
            for col in ["PR-AUC", "F1", f"Recall@{n_insider}"]:
                r[col] = f"{sub[col].mean():.4f} ± {sub[col].std(ddof=1):.4f}"
            summary.append(r)
        print(pd.DataFrame(summary).to_string(index=False))

        # 主表结论用「集成」的 PR-AUC 均值排序
        print(f"\n结论：以均值±标准差报告；若两个特征子集的差异 < 1 个标准差，视为无差异。")
        print(f"结果已存：{csv_path}")

    if args.ablation or args.ablation_only:
        print("\n[消融多种子] 开始（18 组 × {} 种子）…".format(args.seeds))
        from experiments.ablation import build_subsets, eval_subset
        acsv = BASE / "experiments" / "ablation_seeds.csv"
        kcol = f"Recall@{n_insider}"
        # 断点续跑：已有的 (种子, 特征子集) 行直接跳过
        done = set()
        arows = []
        if acsv.exists():
            prev = pd.read_csv(acsv, encoding="utf-8-sig")
            for _, r in prev.iterrows():
                done.add((int(r["种子"]), r["特征子集"]))
            arows = prev.to_dict("records")
            print(f"  发现历史结果 {len(prev)} 行，跳过已完成的 {len(done)} 个组合")

        lof_cache = {}   # LOF 确定性：每个特征子集只算一次，跨种子复用
        subsets = build_subsets()
        for seed in range(args.seeds):
            for name, cols in subsets:
                if (seed, name) in done:
                    continue
                t_sub = time.time()
                res = eval_subset(train_feats, detect_feats, users, cols,
                                  config.CONTAMINATION, seed=seed,
                                  lof_cache=lof_cache)
                for key, m in res.items():
                    if "pr_auc" not in m:
                        continue
                    arows.append({"种子": seed, "特征子集": name, "模型": key,
                                  "PR-AUC": m["pr_auc"], "F1": m["f1"],
                                  kcol: m["recall_at_k"]})
                # 每个子集完成即落盘（机器睡眠也不丢进度）
                pd.DataFrame(arows).to_csv(acsv, index=False, encoding="utf-8-sig")
                print(f"  [种子 {seed}] {name}（{time.time()-t_sub:.0f}s，"
                      f"累计 {time.time()-t0:.0f}s）", flush=True)
            print(f"  消融种子 {seed} 完成（{time.time()-t0:.0f}s）", flush=True)

        adf = pd.DataFrame(arows)
        agg = adf.groupby("特征子集")["PR-AUC"].agg(["mean", "std", "count"])
        base = agg.loc["全量 14 项（基线）", "mean"]
        agg["Δ均值"] = (agg["mean"] - base).round(4)
        print(agg.sort_values("mean", ascending=False).to_string())
        print(f"\n消融多种子结果已存：{acsv}")


if __name__ == "__main__":
    main()
