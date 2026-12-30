# -*- coding: utf-8 -*-
"""生成项目一（深圳AI具身智能产业分析）的 Jupyter Notebook"""
import nbformat as nbf

nb = nbf.v4.new_notebook()
cells = []

cells.append(nbf.v4.new_markdown_cell(
"""# 深圳 AI 具身智能产业分析

**作者：蓝小芬** ｜ 2026年12月

## 项目目标
通过公开产业数据与头部企业梳理，分析深圳 AI 具身智能产业的
规模、产业链结构、资本梯队，回答：**深圳具身智能产业发展现状如何、
头部玩家是谁、这个赛道的人才机会在哪。**

## 数据说明
- 企业图谱：14 家深圳具身智能头部企业（真实公开信息整理）
- 产业指标：16 项产业规模/融资指标（来自白皮书、统计局、脉脉报告等）
"""))

cells.append(nbf.v4.new_markdown_cell("## 第一步：读取数据"))
cells.append(nbf.v4.new_code_cell(
"""import pandas as pd
import re
import os

BASE = r"E:/工作项目/深圳 AI 具身智能产业分析"
df = pd.read_csv(f"{BASE}/data/深圳具身智能企业图谱.csv")
ind = pd.read_csv(f"{BASE}/data/深圳具身智能产业指标.csv")

print(f"企业图谱：{len(df)} 家企业")
print(f"产业指标：{len(ind)} 项")
df.head(5)"""
))

cells.append(nbf.v4.new_markdown_cell("## 第二步：数据清洗（处理文本数值）"))
cells.append(nbf.v4.new_code_cell(
"""def parse_num(x):
    \"\"\"把 '约200' '超100' '市值近500亿港元' 这类文字数值提取成数字\"\"\"
    m = re.search(r"[\\d.]+", str(x))
    return float(m.group()) if m else None

ind["数值_clean"] = ind["数值"].apply(parse_num)
print("清洗后的产业指标（数值>100的项）：")
for _, row in ind.iterrows():
    if row["数值_clean"] is not None and row["数值_clean"] > 100:
        print(f"  {row['指标']}: {row['数值']} {row['单位']}")"""
))

cells.append(nbf.v4.new_markdown_cell("## 第三步：分析 —— 产业链环节分布"))
cells.append(nbf.v4.new_code_cell(
"""chain = df["细分领域"].str.split("-").str[0]
chain_counts = chain.value_counts()
print("产业链环节分布：")
print(chain_counts)"""
))

cells.append(nbf.v4.new_markdown_cell("## 第四步：分析 —— 上市状态分布"))
cells.append(nbf.v4.new_code_cell(
"""status = df["上市状态"].value_counts()
print("企业上市/融资状态分布：")
print(status)"""
))

cells.append(nbf.v4.new_markdown_cell("## 第五步：分析 —— 核心产业指标"))
cells.append(nbf.v4.new_code_cell(
"""print("深圳具身智能产业核心指标（数值>100）：")
for _, row in ind.iterrows():
    if row["数值_clean"] is not None and row["数值_clean"] > 100:
        print(f"  {row['指标']}: {row['数值']} {row['单位']}")"""
))

cells.append(nbf.v4.new_markdown_cell("## 第六步：可视化"))
cells.append(nbf.v4.new_code_cell(
"""import matplotlib.pyplot as plt
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei","SimHei","Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

fig, axes = plt.subplots(2, 2, figsize=(13, 9))

# 图1：产业链环节饼图
ax1 = axes[0][0]
colors1 = ["#4C8BF5","#F5A623","#7ED321","#E74C3C"]
ax1.pie(chain_counts.values, labels=chain_counts.index, autopct="%1.1f%%",
        colors=colors1, startangle=90, textprops={"fontsize":10})
ax1.set_title("深圳具身智能企业 产业链环节分布")

# 图2：上市状态条形图
ax2 = axes[0][1]
ax2.barh(status.index, status.values, color="#4C8BF5")
ax2.set_title("企业上市/融资状态分布")
for i, v in enumerate(status.values):
    ax2.text(v+0.1, i, str(v), va="center")

# 图3：核心指标柱状图
ax3 = axes[1][0]
key = ind[ind["指标"].str.contains("总产值|融资事件|AI岗位|投资机器人")]
ax3.bar(range(len(key)), key["数值_clean"], color="#F5A623")
ax3.set_xticks(range(len(key)))
ax3.set_xticklabels([m.split("2")[0] for m in key["指标"]], rotation=15, fontsize=8)
ax3.set_title("深圳机器人产业核心指标")

# 图4：头部企业估值梯队
ax4 = axes[1][1]
tier = pd.DataFrame({
    "公司": ["优必选","越疆","智平方","众擎","自变量","帕西尼","跨维"],
    "量级(亿)": [500,115,100,100,100,100,100],
}).sort_values("量级(亿)")
ax4.barh(tier["公司"], tier["量级(亿)"], color="#4C8BF5")
ax4.set_title("头部企业市值/估值梯队（亿元）")
ax4.set_xlabel("估值/市值（亿元）")
for i, v in enumerate(tier["量级(亿)"]):
    ax4.text(v+5, i, str(v), va="center", fontsize=8)

plt.tight_layout()
plt.show()"""
))

cells.append(nbf.v4.new_markdown_cell(
"""## 第七步：结论

1. **产业规模**：深圳机器人产业总产值 2426 亿元（+20.56%），AI 岗位招聘增幅全国第一（262.7%）。
2. **产业链结构**：整机（50%）领跑，具身大脑（21.4%）、核心零部件（21.4%）齐头并进。
3. **头部企业**：优必选（500亿港元）、越疆（115亿港元）、智平方/众擎/自变量/帕西尼等百亿独角兽。
4. **人才机会**：SLAM算法、机器人运动规划等岗位供需比仅0.4，严重供不应求；复合型（技术+业务）人才最稀缺。
"""))

nb.cells = cells

out = r"E:/工作项目/深圳 AI 具身智能产业分析/output/深圳AI具身智能产业分析.ipynb"
with open(out, "w", encoding="utf-8") as f:
    nbf.write(nb, f)
print("已生成：", out)
