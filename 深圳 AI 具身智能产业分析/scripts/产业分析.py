# -*- coding: utf-8 -*-
"""
深圳 AI 具身智能产业分析 - 数据统计与可视化
用真实数据回答：
1. 深圳具身智能企业的产业链分布（整机/大脑/核心零部件/工业AI）
2. 各企业的上市/估值梯队
3. 产业规模与融资热度趋势
"""
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

BASE = r"E:/工作项目/深圳 AI 具身智能产业分析"
OUT = f"{BASE}/output"
import os
os.makedirs(OUT, exist_ok=True)

df = pd.read_csv(f"{BASE}/data/深圳具身智能企业图谱.csv")
ind = pd.read_csv(f"{BASE}/data/深圳具身智能产业指标.csv")

print("=" * 60)
print("问题1：深圳具身智能企业 产业链环节分布")
print("=" * 60)
chain = df["细分领域"].str.split("-").str[0]
print(chain.value_counts())
print()

# 数据清洗：把"约200""超100"这类文字数值，提取成数字
def parse_num(x):
    import re
    m = re.search(r"[\d.]+", str(x))
    return float(m.group()) if m else None
ind["数值_clean"] = ind["数值"].apply(parse_num)

print("=" * 60)
print("问题2：上市状态分布")
print("=" * 60)
print(df["上市状态"].value_counts())
print()

print("=" * 60)
print("问题3：核心产业指标（摘录）")
print("=" * 60)
for _, row in ind.iterrows():
    if row["数值_clean"] is not None and row["数值_clean"] > 100:
        print(f"  {row['指标']}: {row['数值']} {row['单位']}")
print()

# ============ 可视化 ============
fig, axes = plt.subplots(2, 2, figsize=(13, 9))

# 图1：产业链环节分布（饼图）
ax1 = axes[0][0]
chain_counts = chain.value_counts()
colors1 = ["#4C8BF5", "#F5A623", "#7ED321", "#E74C3C", "#9B59B6"]
ax1.pie(chain_counts.values, labels=chain_counts.index, autopct="%1.1f%%",
        colors=colors1, startangle=90, textprops={"fontsize": 10})
ax1.set_title("深圳具身智能企业 产业链环节分布")

# 图2：上市/估值梯队（横向条形）
ax2 = axes[0][1]
status = df["上市状态"].value_counts()
ax2.barh(status.index, status.values, color="#4C8BF5")
ax2.set_title("企业上市/融资状态分布")
ax2.set_xlabel("企业数量")
for i, v in enumerate(status.values):
    ax2.text(v + 0.1, i, str(v), va="center")

# 图3：产业规模指标（选取关键几项做柱状）
ax3 = axes[1][0]
key_metrics = ind[ind["指标"].str.contains("总产值|产量|上市企业|独角兽")]
labels = [m.split("2")[0] for m in key_metrics["指标"]]
vals = key_metrics["数值_clean"]
bars = ax3.bar(range(len(labels)), vals, color="#F5A623")
ax3.set_xticks(range(len(labels)))
ax3.set_xticklabels(labels, rotation=15, fontsize=8)
ax3.set_title("深圳机器人产业规模指标")
for i, v in enumerate(vals):
    ax3.text(i, v, str(v), ha="center", va="bottom", fontsize=8)

# 图4：头部企业市值/估值梯队（横向条形图，从高到低）
ax4 = axes[1][1]
tier = pd.DataFrame({
    "公司": ["优必选", "越疆", "智平方", "众擎", "自变量", "帕西尼", "跨维"],
    "量级(亿)": [500, 115, 100, 100, 100, 100, 100],
}).sort_values("量级(亿)")
ax4.barh(tier["公司"], tier["量级(亿)"], color="#4C8BF5")
ax4.set_title("头部企业市值/估值梯队（亿元）")
ax4.set_xlabel("估值/市值（亿元）")
for i, v in enumerate(tier["量级(亿)"]):
    ax4.text(v + 5, i, str(v), va="center", fontsize=8)

plt.tight_layout()
plt.savefig(f"{OUT}/深圳具身智能产业图谱.png", dpi=120)
print("\n图表已保存到 output/深圳具身智能产业图谱.png")
