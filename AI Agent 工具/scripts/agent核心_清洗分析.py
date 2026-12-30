# -*- coding: utf-8 -*-
"""
AI Agent 核心：数据清洗 + 指标计算
流程：读取脏数据 → 清洗 → 算周报指标 → 存成中间结果（JSON）
"""
import pandas as pd
import json

BASE = r"E:/工作项目/AI Agent 工具"
df = pd.read_excel(f"{BASE}/data/原始销售数据.xlsx")

# ===== 数据清洗 =====
# 1. 统一日期格式（去掉时间部分）
df["日期"] = df["日期"].astype(str).str.split(" ").str[0]
df["日期"] = pd.to_datetime(df["日期"])

# 2. 统一区域名（"广东" → "华南"）
df["区域"] = df["区域"].replace({"广东": "华南"})

# 3. 填充空值：用"同产品同区域的均值"填补销量和销售额
df["销量"] = df.groupby(["产品", "区域"])["销量"].transform(
    lambda x: x.fillna(x.mean())
)
df["销售额"] = df["销量"] * df["单价"]  # 销售额由销量*单价重新计算，保证一致

print("清洗完成：")
print(f"  空值剩余：{df.isnull().sum().sum()}")
print(f"  日期范围：{df['日期'].min()} ~ {df['日期'].max()}")
print(f"  区域：{df['区域'].unique().tolist()}")

# ===== 计算周报指标 =====
metrics = {}

# 1. 整体 GMV
metrics["总GMV"] = round(df["销售额"].sum(), 0)
metrics["总销量"] = int(df["销量"].sum())
metrics["订单数"] = len(df)
# 修正：客单价 = 总销售额 / 总销量（即平均每件商品的价格）
metrics["客单价"] = round(df["销售额"].sum() / df["销量"].sum(), 0)

# 2. 按区域分组
by_region = df.groupby("区域").agg(
    GMV=("销售额", "sum"),
    销量=("销量", "sum"),
    订单数=("销售额", "count"),
).reset_index()
by_region["GMV"] = by_region["GMV"].round(0)
metrics["区域分布"] = by_region.to_dict("records")

# 3. 按产品分组
by_product = df.groupby("产品").agg(
    GMV=("销售额", "sum"),
    销量=("销量", "sum"),
).reset_index().sort_values("GMV", ascending=False)
by_product["GMV"] = by_product["GMV"].round(0)
metrics["产品分布"] = by_product.to_dict("records")

# 4. 按渠道分组
by_channel = df.groupby("销售渠道").agg(
    GMV=("销售额", "sum"),
    订单数=("销售额", "count"),
).reset_index()
by_channel["GMV"] = by_channel["GMV"].round(0)
metrics["渠道分布"] = by_channel.to_dict("records")

# 5. 按周分组（看趋势）
df["周"] = df["日期"].dt.strftime("第%U周")
by_week = df.groupby("周").agg(GMV=("销售额", "sum")).reset_index()
by_week["GMV"] = by_week["GMV"].round(0)
metrics["周趋势"] = by_week.to_dict("records")

# 6. 区域GMV占比（找出最大贡献区）
region_gmv = {r["区域"]: r["GMV"] for r in metrics["区域分布"]}
top_region = max(region_gmv, key=region_gmv.get)
metrics["最大贡献区域"] = top_region
metrics["区域GMV占比"] = {k: round(v/sum(region_gmv.values())*100, 1) for k, v in region_gmv.items()}

# 保存中间结果
with open(f"{BASE}/output/分析结果.json", "w", encoding="utf-8") as f:
    json.dump(metrics, f, ensure_ascii=False, indent=2)

print("\n分析结果已保存到 output/分析结果.json")
print(f"\n关键指标预览：")
print(f"  总GMV：{metrics['总GMV']} 元")
print(f"  最大贡献区域：{top_region}（占比 {metrics['区域GMV占比'][top_region]}%）")
print(f"  TOP1 产品：{metrics['产品分布'][0]['产品']}")
