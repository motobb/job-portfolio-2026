# -*- coding: utf-8 -*-
"""生成一份模拟真实销售数据的 Excel（带脏数据，供 AI Agent 清洗）"""
import pandas as pd
import numpy as np
import random

np.random.seed(42)
random.seed(42)

# 生成 4 周的销售数据，故意加入脏数据
dates = pd.date_range(start="2026-11-30", periods=28, freq="D")
regions = ["华南", "华东", "华北", "西南"]
products = ["智能手环", "AI音箱", "扫地机器人", "智能门锁"]

rows = []
for d in dates:
    for r in random.sample(regions, k=random.randint(2, 4)):  # 每天随机2-4个区有单
        for p in random.sample(products, k=random.randint(1, 3)):  # 每区随机1-3个产品
            qty = random.randint(5, 50)
            price = random.choice([199, 299, 399, 599, 899])
            revenue = qty * price
            rows.append({
                "日期": d.strftime("%Y-%m-%d"),
                "区域": r,
                "产品": p,
                "销量": qty,
                "单价": price,
                "销售额": revenue,
                "销售渠道": random.choice(["线上", "线下", "直播"]),
            })

df = pd.DataFrame(rows)

# 故意制造脏数据（模拟真实情况）
# 1. 插入空值
for _ in range(15):
    idx = random.randint(0, len(df)-1)
    col = random.choice(["销量", "销售额"])
    df.loc[idx, col] = np.nan

# 2. 日期格式不统一（有的带时间，有的不带）
for _ in range(10):
    idx = random.randint(0, len(df)-1)
    df.loc[idx, "日期"] = df.loc[idx, "日期"] + " 10:30:00"

# 3. 区域名不一致（有的写"广东"，其实该是"华南"）
for _ in range(8):
    idx = random.randint(0, len(df)-1)
    if df.loc[idx, "区域"] == "华南":
        df.loc[idx, "区域"] = "广东"

out = r"E:/工作项目/AI Agent 工具/data/原始销售数据.xlsx"
df.to_excel(out, index=False)
print(f"已生成：{out}")
print(f"共 {len(df)} 行数据")
print("\n数据预览（前8行）：")
print(df.head(8).to_string())
print("\n脏数据检查：")
print(f"空值数量：{df.isnull().sum().sum()}")
print(f"日期格式不统一的行数：{df['日期'].str.contains(':').sum()}")
print(f"区域名'广东'的行数：{(df['区域']=='广东').sum()}")
