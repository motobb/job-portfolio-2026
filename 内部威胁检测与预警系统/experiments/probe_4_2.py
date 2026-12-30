# -*- coding: utf-8 -*-
"""探查图 4.2 的素材：找「训练期平稳、检测期有明显偏离」的内鬼用户—特征对。"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import config
from src.features import FEATURE_COLUMNS, FEATURE_CN, extract_daily_features
from src.pipeline import load_logs, split_dates

logs = load_logs()
print(f"日志 {len(logs)} 条，用户 {logs['user_id'].nunique()} 人")
feats = extract_daily_features(logs)
print(f"特征表 {feats.shape}")

train_dates, detect_dates = split_dates(
    logs["date"], config.TRAIN_RATIO, getattr(config, "TRAIN_END_DATE", None))
print(f"训练期 {min(train_dates)} ~ {max(train_dates)}  共 {len(train_dates)} 天")
print(f"检测期 {min(detect_dates)} ~ {max(detect_dates)}  共 {len(detect_dates)} 天")

users = logs.groupby("user_id")["true_label"].max()
insiders = users[users == 1].index.tolist()
print(f"内鬼 {len(insiders)} 人")

df = feats.reset_index()
df["date"] = pd.to_datetime(df["date"])
tr = df[df["date"].isin(pd.to_datetime(train_dates))]
de = df[df["date"].isin(pd.to_datetime(detect_dates))]

rows = []
for uid in insiders:
    a = tr[tr["user_id"] == uid]
    b = de[de["user_id"] == uid]
    if len(a) < 30 or len(b) < 30:
        continue
    for col in FEATURE_COLUMNS:
        mu, sd = a[col].mean(), a[col].std()
        if sd is None or sd < 0.3 or mu <= 0:
            continue
        z = (b[col] - mu) / sd
        rows.append({
            "user": uid, "feat": col, "cn": FEATURE_CN[col],
            "mu": round(mu, 2), "sd": round(sd, 2),
            "zmax": round(float(z.max()), 2),
            "zabs_p95": round(float(z.abs().quantile(0.95)), 2),
            "n_tr": len(a), "n_de": len(b),
            "tr_cv": round(float(sd / mu), 3),
        })

r = pd.DataFrame(rows).sort_values("zmax", ascending=False)
pd.set_option("display.width", 200)
print("\n=== 偏离最大的 20 组（训练期 CV 小 = 基带窄 = 图好看）===")
print(r.head(20).to_string(index=False))

print("\n=== 按 训练期变异系数 升序、且 zmax>6 的前 15 组 ===")
print(r[(r["zmax"] > 6)].sort_values("tr_cv").head(15).to_string(index=False))
