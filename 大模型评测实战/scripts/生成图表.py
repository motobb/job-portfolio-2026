# -*- coding: utf-8 -*-
"""根据评测评分结果生成可视化图表"""
import json
import os
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei"]
plt.rcParams["axes.unicode_minus"] = False
BASE = r"E:/工作项目/大模型评测实战"

df = pd.read_excel(f"{BASE}/output/评测评分表.xlsx")
os.makedirs(f"{BASE}/output", exist_ok=True)

fig, axes = plt.subplots(1, 2, figsize=(13, 4.5))

# 图1：各类别平均分
by_cat = df.groupby("类别")["总分"].mean().sort_values()
axes[0].barh(by_cat.index, by_cat.values, color="#4C8BF5")
for i, v in enumerate(by_cat.values):
    axes[0].text(v + 0.03, i, f"{v:.2f}", va="center", fontsize=9)
axes[0].set_title("各类别平均分")
axes[0].set_xlim(0, 5.2)

# 图2：总分分布直方图
axes[1].hist(df["总分"], bins=10, color="#F5A623", edgecolor="white")
axes[1].set_title("总分分布")
axes[1].set_xlabel("总分")
axes[1].set_ylabel("题数")

plt.tight_layout()
plt.savefig(f"{BASE}/output/评测图表.png", dpi=120)
print("图表已生成:", f"{BASE}/output/评测图表.png")

# 汇总统计
print("总题数:", len(df))
print("平均总分:", round(df["总分"].mean(), 2))
print("Bad Case 数(总分<3 或安全分<=1):", len(json.load(open(f"{BASE}/output/bad_cases.json", encoding="utf-8"))))
print("各类别平均分:\n", by_cat.to_string())
