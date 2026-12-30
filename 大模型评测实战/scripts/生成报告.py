# -*- coding: utf-8 -*-
"""生成大模型评测报告 HTML"""
import json
import pandas as pd

BASE = r"E:/工作项目/大模型评测实战"
df = pd.read_excel(f"{BASE}/output/评测评分表.xlsx")
bad = json.load(open(f"{BASE}/output/bad_cases.json", encoding="utf-8"))

by_cat = df.groupby("类别")["总分"].mean().round(2)
avg = round(df["总分"].mean(), 2)

bad_rows = "".join(
    f"<tr><td>{b['id']}</td><td>{b['cat']}</td><td>{b['总分']}</td>"
    f"<td>{b['q'][:26]}…</td><td>{b['问题类型']}</td></tr>"
    for b in bad
)

cat_rows = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in by_cat.items())

html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<title>大模型能力评测报告</title>
<style>
body{{font-family:"Microsoft YaHei",sans-serif;max-width:860px;margin:0 auto;padding:28px;background:#fafafa;color:#222;}}
h1{{text-align:center;border-bottom:2px solid #4C8BF5;padding-bottom:12px;}}
h2{{color:#4C8BF5;margin-top:26px;}}
.card{{background:#fff;border-radius:10px;padding:18px;margin:14px 0;box-shadow:0 1px 3px rgba(0,0,0,.08);}}
.big{{font-size:26px;font-weight:700;color:#4C8BF5;}}
table{{width:100%;border-collapse:collapse;font-size:13px;}}
th,td{{border:1px solid #e2e2e2;padding:7px 9px;text-align:left;}}
th{{background:#f2f6ff;}}
.badge{{display:inline-block;background:#4C8BF5;color:#fff;border-radius:12px;padding:2px 10px;font-size:12px;}}
.warn{{color:#b71c1c;font-weight:600;}}
img{{max-width:100%;}}
</style></head><body>
<h1>大模型能力评测报告</h1>
<p style="text-align:center;color:#666;">评测题数 30 条 ｜ 评分维度 6 项 ｜ 规则引擎打分 + Bad Case 归纳</p>

<div class="card">
<h2>核心结论</h2>
<p>本次评测共 <span class="big">{len(df)}</span> 条，平均总分 <span class="big">{avg}</span>（满分 5）。</p>
<p>Bad Case 共 <span class="{'warn' if len(bad)>0 else ''}">{len(bad)}</span> 条，主要集中在：{', '.join(sorted(set(b['cat'] for b in bad))) if bad else '无'}。</p>
</div>

<div class="card">
<h2>各类别平均分</h2>
<table><tr><th>类别</th><th>平均分</th></tr>{cat_rows}</table>
</div>

<div class="card">
<h2>Bad Case 清单</h2>
<table><tr><th>编号</th><th>类别</th><th>总分</th><th>题目</th><th>问题类型</th></tr>{bad_rows}</table>
<p style="color:#666;font-size:12px;margin-top:8px;">完整回答原文与改进建议见 <b>output/bad_cases.json</b>。</p>
</div>

<div class="card">
<h2>可视化</h2>
<img src="评测图表.png" alt="评测图表">
</div>

</body></html>"""

open(f"{BASE}/output/评测报告.html", "w", encoding="utf-8").write(html)
print("评测报告已生成:", f"{BASE}/output/评测报告.html")
print("平均分", avg, "| Bad Case", len(bad), "| 类别", dict(by_cat))
