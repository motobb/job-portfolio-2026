# -*- coding: utf-8 -*-
"""
AI Agent 最终输出：生成图表 + 整合成完整 HTML 周报
"""
import pandas as pd
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

BASE = r"E:/工作项目/AI Agent 工具"
df = pd.read_excel(f"{BASE}/data/原始销售数据.xlsx")

# 重新清洗（和前面一致）
df["日期"] = df["日期"].astype(str).str.split(" ").str[0]
df["日期"] = pd.to_datetime(df["日期"])
df["区域"] = df["区域"].replace({"广东": "华南"})
df["销量"] = df.groupby(["产品", "区域"])["销量"].transform(lambda x: x.fillna(x.mean()))
df["销售额"] = df["销量"] * df["单价"]

# 读 AI 结论
with open(f"{BASE}/output/周报结论.txt", "r", encoding="utf-8") as f:
    ai_text = f.read()

# ===== 生成 3 张图 =====
fig, axes = plt.subplots(1, 3, figsize=(15, 4))

# 图1：区域GMV
ax1 = axes[0]
by_region = df.groupby("区域")["销售额"].sum().sort_values()
ax1.barh(by_region.index, by_region.values/10000, color="#4C8BF5")
ax1.set_title("各区域 GMV（万元）")
for i, v in enumerate(by_region.values/10000):
    ax1.text(v+0.5, i, f"{v:.1f}", va="center")

# 图2：产品GMV
ax2 = axes[1]
by_product = df.groupby("产品")["销售额"].sum().sort_values()
ax2.barh(by_product.index, by_product.values/10000, color="#F5A623")
ax2.set_title("各产品 GMV（万元）")
for i, v in enumerate(by_product.values/10000):
    ax2.text(v+0.5, i, f"{v:.1f}", va="center")

# 图3：周趋势
ax3 = axes[2]
df["周"] = df["日期"].dt.strftime("第%U周")
by_week = df.groupby("周")["销售额"].sum()
ax3.plot(range(len(by_week)), by_week.values/10000, marker="o", color="#7ED321", linewidth=2)
ax3.set_xticks(range(len(by_week)))
ax3.set_xticklabels(by_week.index, rotation=45, fontsize=8)
ax3.set_title("周 GMV 趋势（万元）")

plt.tight_layout()
plt.savefig(f"{BASE}/output/周报图表.png", dpi=120)
print("图表已生成：output/周报图表.png")

# ===== 生成完整 HTML 周报 =====
html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<title>AI 自动生成周报</title>
<style>
body{{font-family:"Microsoft YaHei",sans-serif;max-width:900px;margin:0 auto;padding:30px;background:#fafafa;}}
h1{{text-align:center;color:#333;border-bottom:2px solid #4C8BF5;padding-bottom:15px;}}
h2{{color:#4C8BF5;margin-top:30px;}}
.card{{background:white;padding:20px;border-radius:10px;margin:20px 0;box-shadow:0 2px 4px rgba(0,0,0,0.1);}}
.insight{{background:#f0f6ff;border-left:4px solid #4C8BF5;padding:15px;margin:10px 0;border-radius:5px;}}
.badge{{display:inline-block;background:#4C8BF5;color:white;padding:3px 10px;border-radius:15px;font-size:12px;}}
img{{max-width:100%;margin:20px 0;}}
</style>
</head>
<body>
<h1>📊 销售周报（AI 自动生成）</h1>
<p style="text-align:center;color:#666;">报告期间：2026-11-30 ~ 2026-12-27 ｜ 生成方式：Python + AI Agent</p>

<div class="card">
<h2>🤖 AI 核心结论</h2>
<div class="insight">
{ai_text.replace(chr(10)+chr(10), "</div><div class='insight'>")}
</div>
</div>

<div class="card">
<h2>📈 数据图表</h2>
<img src="周报图表.png" alt="周报图表">
</div>

<div class="card">
<h2>⚙️ 技术说明</h2>
<p>本报告由 AI Agent 自动生成，流程如下：</p>
<p>1. <strong>数据清洗</strong>：自动处理空值（13处）、统一日期格式（10处）、规范区域名（"广东"→"华南"）</p>
<p>2. <strong>指标计算</strong>：用 pandas 计算 GMV、销量、客单价、区域/产品/渠道分布</p>
<p>3. <strong>AI 生成结论</strong>：基于业务规则引擎，自动输出 3 条洞察 + 1 条建议</p>
<p>4. <strong>可视化</strong>：自动生成 3 张图表，整合成 HTML 周报</p>
</div>

</body>
</html>"""

with open(f"{BASE}/output/AI自动周报.html", "w", encoding="utf-8") as f:
    f.write(html)

print("完整周报已生成：output/AI自动周报.html")
