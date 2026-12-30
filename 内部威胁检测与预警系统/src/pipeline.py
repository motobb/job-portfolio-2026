# -*- coding: utf-8 -*-
"""每日流水线：采集 → 特征 → 训练/检测 → 预警 → 入库。

对应 PPT 系统页的五模块：
  ① 日志采集   ② 特征计算   ③ 异常检测   ④ 预警分级   ⑤ 可视化看板（Flask 负责）
本模块负责 ①-④，跑一次就把 ④ 的结果全部写进 SQLite，看板只读库。

「每日」的含义：正式部署时由定时任务每天调用一次 run()；
历史数据学基线、当天数据出预警。开发阶段一次跑完整段时间轴，
把检测期当成「若干个连续的今天」。
"""

from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd

import config
from src import db
from src.evaluate import (evaluate_user_level, print_report,
                          user_level_from_column, user_level_scores)
from src.features import (FEATURE_CN, FEATURE_COLUMNS, FEATURE_DIMENSION,
                          extract_daily_features)
from src.models import ModelBundle, train_bundle
from src.warn import (build_alert_rows, compute_thresholds, explain_features,
                      format_features, grade_level)


def load_logs(source=None):
    """按配置读取日志：模拟数据或 CERT r4.2。"""
    source = source or config.DATA_SOURCE
    if source == "cert":
        from src.cert_loader import load_cert_logs
        print(f"[1] 读取 CERT 数据集：{config.CERT_DIR}")
        return load_cert_logs(config.CERT_DIR)

    from src.simulate import generate_logs
    print("[1] 生成模拟日志（未接真实数据时用，用来跑通链路）")
    df = generate_logs(
        n_users=config.SIM_USERS,
        n_days=config.SIM_DAYS,
        insider_rate=config.SIM_INSIDER_RATE,
        start=config.SIM_START,
        seed=config.SIM_SEED,
    )
    print(f"    {len(df)} 条日志，{df.user_id.nunique()} 个用户，"
          f"{df.date.nunique()} 天")
    return df


def split_dates(dates, train_ratio, train_end=None):
    """切分基线学习期与检测期。

    两种切法：
      ① 指定 train_end（如 CERT r4.2 的 "2010-05-31"）：按日期切，
         保证训练期里没有内鬼行为；
      ② 不指定：按前 train_ratio 的日期数切（模拟数据用）。

    ⚠️ train_end 缺省时自动读 config.TRAIN_END_DATE——防止调用方漏传参数
    悄悄退化成比例切分（实验脚本曾踩过这个坑：检测期只剩最后 9 万条，
    把内鬼最活跃的 2010 年 6–12 月全排除了）。
    """
    dates = sorted(pd.to_datetime(pd.Series(dates).unique()))
    if train_end is None:
        train_end = getattr(config, "TRAIN_END_DATE", None)
    if train_end is not None:
        end = pd.Timestamp(train_end)
        train = [d for d in dates if d <= end]
        detect = [d for d in dates if d > end]
        if train and detect:
            return train, detect
        print(f"    [警告] train_end={train_end} 切分出空区间，回退到比例切分")
    cut = max(1, int(len(dates) * train_ratio))
    return dates[:cut], dates[cut:]


def run(source=None, db_path=None, bundle_path=None, verbose=True):
    bundle_path = Path(bundle_path or config.BUNDLE_PATH)
    db_path = Path(db_path or config.DB_PATH)
    t0 = time.time()

    # ---------- ① 采集 ----------
    logs = load_logs(source)
    logs.to_csv(config.LOG_PATH, index=False, encoding="utf-8-sig")

    # ---------- ② 特征 ----------
    feats = extract_daily_features(logs)
    print(f"[2] 特征：{len(feats)} 条用户×天记录 × {len(FEATURE_COLUMNS)} 项（三维）")

    train_dates, detect_dates = split_dates(
        logs["date"], config.TRAIN_RATIO, getattr(config, "TRAIN_END_DATE", None))
    train_mask = feats.index.get_level_values("date").isin(train_dates)
    train_feats = feats[train_mask]

    # 样本太少的天/用户不进基线，避免个人基线不可信
    counts = train_feats.groupby(level="user_id").size()
    keep_users = counts[counts >= config.MIN_TRAIN_DAYS].index
    train_feats = train_feats[train_feats.index.get_level_values("user_id").isin(keep_users)]
    print(f"    基线学习期 {train_dates[0].date()} ~ {train_dates[-1].date()}"
          f"（{len(train_dates)} 天，{train_feats.shape[0]} 条）")
    print(f"    检测期     {detect_dates[0].date()} ~ {detect_dates[-1].date()}"
          f"（{len(detect_dates)} 天）")

    # ---------- ③ 训练 + 检测 ----------
    bundle = train_bundle(train_feats, contamination=config.CONTAMINATION)
    scores = bundle.score_frame(feats)
    # 阈值按训练期综合分的分位数定，随后一并存进模型包，看板/手动检测都用它
    high_th, medium_th = compute_thresholds(
        bundle.score_frame(train_feats)["score"],
        config.HIGH_QUANTILE, config.MEDIUM_QUANTILE)
    bundle.meta["high_threshold"] = high_th
    bundle.meta["medium_threshold"] = medium_th
    bundle.save(bundle_path)
    print(f"[3] 三模型已训练并保存：{bundle_path.name}"
          f"（孤立森林 / LOF / 自编码器）")
    print(f"    分级阈值：高危 ≥ {high_th:.3f}，中危 ≥ {medium_th:.3f}"
          f"（训练期 {int(config.HIGH_QUANTILE*100)}% / "
          f"{int(config.MEDIUM_QUANTILE*100)}% 分位）")

    # 阶段与分级：向量化，别用 iterrows（真实数据 33 万行，逐行会慢十倍）
    train_set = set(pd.to_datetime(pd.Series(train_dates)))
    is_train = scores.index.get_level_values("date").isin(train_set)
    scores["phase"] = np.where(is_train, "train", "detect")
    scores["level"] = np.where(
        is_train, "baseline",
        np.where(scores["score"] >= high_th, "high",
                 np.where(scores["score"] >= medium_th, "medium", "low")))
    scores["top_features"] = "—"

    # 只有「需要报警」的行才算命中特征（高危/中危），低危与基线期留空
    alert_idx = scores.index[(scores["level"].isin(["high", "medium"]))]
    if len(alert_idx):
        feats_sel = feats.loc[alert_idx]
        base = bundle.baseline_mean.reindex(feats_sel.index.get_level_values("user_id"))
        base_std = bundle.baseline_std.reindex(feats_sel.index.get_level_values("user_id"))
        # 无历史用户退到全局基线
        base = base.fillna(bundle.global_mean)
        base_std = base_std.fillna(bundle.global_std).replace(0, np.nan).fillna(1.0)
        z = ((feats_sel.values - base.values) / base_std.values)
        z = np.nan_to_num(z, nan=0.0, posinf=0.0, neginf=0.0)
        tops = []
        for row_z, row_f, row_b in zip(z, feats_sel.values, base.values):
            hits = []
            for i in np.argsort(-row_z):
                if row_z[i] < 0.8 or len(hits) >= config.TOP_FEATURES:
                    break
                code = FEATURE_COLUMNS[i]
                hits.append({
                    "code": code,
                    "name": FEATURE_CN[code],
                    "dimension": FEATURE_DIMENSION[code],
                    "value": round(float(row_f[i]), 2),
                    "baseline": round(float(row_b[i]), 2),
                    "z": round(float(row_z[i]), 2),
                })
            tops.append(format_features(hits) if hits else "无明显偏离")
        scores.loc[alert_idx, "top_features"] = tops

    # ---------- ④ 预警（连续 N 天合并，孤立单日中危抑制）----------
    detect_scores = scores[scores["phase"] == "detect"]
    raw_alertable = int((detect_scores["level"].isin(["high", "medium"])).sum())
    alerts = build_alert_rows(detect_scores, feats, bundle, high_th, medium_th,
                              streak_days=config.ALERT_STREAK_DAYS)
    alerts.sort(key=lambda a: (a["date"], a["score"]), reverse=True)
    n_high = sum(1 for a in alerts if a["level"] == "high")
    n_suppressed = raw_alertable - sum(a["days"] for a in alerts)
    print(f"[4] 预警（合并后）：高危 {n_high} 条，中危 {len(alerts) - n_high} 条"
          f"（涉及 {len({a['user_id'] for a in alerts})} 个用户）")
    print(f"    触达天数 {raw_alertable} 天 → 合并为 {len(alerts)} 条事件；"
          f"孤立单日中危抑制 {max(n_suppressed, 0)} 天"
          f"（规则：高危单日即报，中危需连续 {config.ALERT_STREAK_DAYS} 天）")

    # ---------- ⑤ 入库 ----------
    db.init_db(db_path)
    db.reset_tables(db_path)
    users = (logs.groupby("user_id")["true_label"].max().reset_index())
    db.save_users(db_path, users)
    db.save_features(db_path, feats)
    db.save_scores(db_path, scores.reset_index())
    db.save_alerts(db_path, alerts)
    print(f"[5] 已入库：{db_path}")

    # ---------- 评估（论文实验章节用）----------
    us = user_level_scores(scores, users)
    metrics = evaluate_user_level(us)
    print_report("综合分（三模型均值）", metrics)
    for key, col in (("孤立森林", "score_if"), ("LOF", "score_lof"), ("自编码器", "score_ae")):
        d = user_level_from_column(detect_scores, users, col)
        print_report(key, evaluate_user_level(d))

    print(f"\n完成，用时 {time.time() - t0:.1f}s。启动看板：python app.py")
    return {"bundle": bundle, "scores": scores, "alerts": alerts, "metrics": metrics}


if __name__ == "__main__":
    run()