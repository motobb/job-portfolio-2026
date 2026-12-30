# -*- coding: utf-8 -*-
"""
AI Agent 生成周报文字结论
用规则引擎模拟"AI 总结"（不依赖外部 API，保证能跑）
后面可以替换成真实大模型 API（通义/DeepSeek）
"""
import json

BASE = r"E:/工作项目/AI Agent 工具"

with open(f"{BASE}/output/分析结果.json", "r", encoding="utf-8") as f:
    m = json.load(f)

def generate_insights(m):
    """根据分析结果，生成 3 条业务洞察 + 1 条建议"""
    insights = []

    # 洞察1：整体表现
    insights.append(
        f"本周总 GMV 达 {m['总GMV']/10000:.1f} 万元，"
        f"共 {m['订单数']} 笔订单、{m['总销量']} 件商品，"
        f"平均单价 {m['客单价']:.0f} 元/件，"
        f"整体销售表现{'强劲' if m['总GMV'] > 2000000 else '平稳'}。"
    )

    # 洞察2：区域贡献
    top = m["最大贡献区域"]
    ratio = m["区域GMV占比"][top]
    insights.append(
        f"区域贡献方面，{top}以 {ratio}% 的占比领跑，"
        f"是本周业绩增长的核心驱动力。"
        f"{'建议继续加大该区域资源投放。' if ratio > 30 else '各区域分布较为均衡。'}"
    )

    # 洞察3：产品结构
    top_product = m["产品分布"][0]
    insights.append(
        f"产品层面，{top_product['产品']}以 {top_product['GMV']/10000:.1f} 万元 GMV 位居第一，"
        f"销量 {int(top_product['销量'])} 件，"
        f"{'属于爆款单品，建议保持库存。' if top_product['GMV'] > 500000 else '需关注转化提升。'}"
    )

    # 建议
    low_region = min(m["区域GMV占比"], key=m["区域GMV占比"].get)
    insights.append(
        f"⚡ 建议：{low_region}当前 GMV 占比仅 {m['区域GMV占比'][low_region]}%，"
        f"为四大区最低，建议下周重点排查该区域的渠道覆盖和促销策略。"
    )

    return insights

insights = generate_insights(m)

# 保存文字结论
report_text = "\n\n".join(insights)
with open(f"{BASE}/output/周报结论.txt", "w", encoding="utf-8") as f:
    f.write("【AI 自动生成周报结论】\n\n" + report_text)

print("AI 周报结论已生成：\n")
print(report_text)
