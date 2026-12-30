# -*- coding: utf-8 -*-
"""用户级聚合口径对比实验（论文第 6 章「评估口径」小节用）。

问题：日粒度分数要聚合成「一个用户一个分」，才能排序、才能算 PR-AUC。
      聚合方式不同，结论会差很多，所以必须实证选一个，而不是拍脑袋。

比较四种口径（都用同一份 daily_scores，不重训模型）：
  1. max        检测期内单日最高分
  2. roll_w      N 日滑动均值的峰值（看持续异常）
  3. topk       最高的 k 天均值（去掉极端单点，又保留强度）
  4. ratio      达到高危阈值的天数占比（看频率）

输出：按 PR-AUC 与 Recall@K 排序的对比表，写 CSV 到 experiments/agg_compare.csv

用法：
    python experiments/agg_compare.py
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import config

HIGH_TH_DEFAULT = 0.946      # 由流水线写入模型包，这里做兜底


def load_daily(db_path: Path) -> pd.DataFrame:
    conn = sqlite3.connect(db_path)
    df = pd.read_sql(
        "SELECT s.user_id, s.date, s.score, s.score_if, s.score_lof, s.score_ae, "
        "       u.true_label "
        "FROM daily_scores s LEFT JOIN users u ON u.user_id = s.user_id "
        "WHERE s.phase = 'detect'", conn)
    conn.close()
    df["date"] = pd.to_datetime(df["date"])
    return df.sort_values(["user_id", "date"]).reset_index(drop=True)


def agg_max(g: pd.DataFrame, col: str) -> pd.Series:
    return g.groupby("user_id")[col].max()


def agg_roll(g: pd.DataFrame, col: str, window: int = 7) -> pd.Series:
    roll = g.groupby("user_id")[col].transform(
        lambda s: s.rolling(window, min_periods=1).mean())
    return g.assign(_v=roll).groupby("user_id")["_v"].max()


def agg_topk(g: pd.DataFrame, col: str, k: int = 3) -> pd.Series:
    return g.groupby("user_id")[col].apply(lambda s: s.nlargest(k).mean())


def agg_ratio(g: pd.DataFrame, col: str, th: float = HIGH_TH_DEFAULT) -> pd.Series:
    return g.groupby("user_id")[col].apply(lambda s: float((s >= th).mean()))


def evaluate(score: pd.Series, label: pd.Series, k_pos: int) -> dict:
    score = score.fillna(0.0)
    label = label.reindex(score.index).fillna(0).astype(int)
    ap = float(average_precision_score(label, score))
    order = score.sort_values(ascending=False).index
    top15 = int(label.loc[order[:15]].sum())
    topk = int(label.loc[order[:k_pos]].sum())
    return {"pr_auc": round(ap, 4), "recall@70": topk, "top15命中": top15}


def main():
    db_path = Path(getattr(config, "DB_PATH", BASE / "data" / "insider.db"))
    if not db_path.exists():
        print(f"找不到 {db_path}，请先跑 python run_daily.py")
        return
    df = load_daily(db_path)
    if df.empty:
        print("daily_scores 里没有检测期数据")
        return
    label = df.groupby("user_id")["true_label"].max()
    n_pos = int(label.sum())
    print(f"样本 {len(label)} 人，其中内鬼 {n_pos} 人｜数据源 {config.DATA_SOURCE}")

    rows = []
    for col, col_cn in (("score", "综合分"), ("score_if", "孤立森林"),
                        ("score_lof", "LOF"), ("score_ae", "自编码器")):
        for name, fn in (("max 单日峰值", lambda g, c=col: agg_max(g, c)),
                         ("roll7 7日均值峰值", lambda g, c=col: agg_roll(g, c, 7)),
                         ("roll14 14日均值峰值", lambda g, c=col: agg_roll(g, c, 14)),
                         ("top3 前三日均值", lambda g, c=col: agg_topk(g, c, 3)),
                         ("ratio 超阈值天数占比", lambda g, c=col: agg_ratio(g, c))):
            m = evaluate(fn(df), label, n_pos)
            rows.append({"模型": col_cn, "聚合方式": name, **m,
                         "recall@70率": f"{m['recall@70']}/{n_pos}"})

    out = pd.DataFrame(rows)
    csv_path = BASE / "experiments" / "agg_compare.csv"
    out.to_csv(csv_path, index=False, encoding="utf-8-sig")

    for col_cn in out["模型"].unique():
        sub = out[out["模型"] == col_cn].sort_values("pr_auc", ascending=False)
        print(f"\n===== {col_cn} =====")
        print(sub[["聚合方式", "pr_auc", "recall@70率", "top15命中"]]
              .to_string(index=False))

    best = out.sort_values("pr_auc", ascending=False).iloc[0]
    print(f"\n最优组合：{best['模型']} + {best['聚合方式']}"
          f"（PR-AUC {best['pr_auc']}, Recall@70 {best['recall@70率']}）")
    print(f"对比表已存：{csv_path}")


if __name__ == "__main__":
    main()
