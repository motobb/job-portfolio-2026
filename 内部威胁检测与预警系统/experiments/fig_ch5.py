# -*- coding: utf-8 -*-
"""论文第 5 章插图：图 5.1 系统模块划分与数据流。

画法与 fig_struct.py 一致：
  - 灰阶填充 + 实线边框 + 箭头，黑白打印不糊；
  - 图内不写标题（图名由论文题注给出）；
  - 内容全部对着源码写：模块文件名、路由、行数、库内条数都是实测值。

运行：
    cd D:\\毕业论文平台
    python experiments/fig_ch5.py
产出：experiments/figures/thesis/fig5_1_modules.png（300 dpi）
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(__file__).resolve().parents[1] / "experiments" / "figures" / "thesis"
OUT.mkdir(parents=True, exist_ok=True)

G1, G2, G3 = "#F7F7F7", "#ECECEC", "#DCDCDC"
EDGE = "#1A1A1A"
DPI = 300


def canvas(w_in, h_in, xmax=10.0, ymax=8.0):
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    fig.subplots_adjust(left=0.004, right=0.996, top=0.996, bottom=0.004)
    return fig, ax


def band(ax, x, y, w, h, title):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.015,rounding_size=0.12",
        linewidth=1.3, edgecolor=EDGE, facecolor="white", linestyle="--", zorder=1))
    ax.text(x + 0.22, y + h - 0.26, title, ha="left", va="center",
            fontsize=9.0, weight="bold", zorder=3)


def mod(ax, x, y, w, h, title, sub, fc=G2, fs=8.4, sub_fs=7.2, sub_y=0.42):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.0, edgecolor=EDGE, facecolor=fc, zorder=2))
    ax.text(x + w / 2, y + h - 0.30, title, ha="center", va="center",
            fontsize=fs, weight="bold", zorder=4)
    ax.text(x + w / 2, y + sub_y, sub, ha="center", va="center",
            fontsize=sub_fs, zorder=4, linespacing=1.45)


def arrow(ax, xy1, xy2, dashed=False):
    ax.add_patch(FancyArrowPatch(
        xy1, xy2, arrowstyle="-|>", mutation_scale=13, linewidth=1.1,
        color=EDGE, linestyle="--" if dashed else "-",
        shrinkA=1, shrinkB=1, zorder=5))


def draw():
    fig, ax = canvas(6.8, 5.05, ymax=8.25)

    # ---------------- 上层：离线批处理 ----------------
    band(ax, 0.20, 6.20, 9.60, 1.95,
         "离线批处理　pipeline.run 顺序执行 ①→⑤，由 run_daily.py 每日调用")
    xs = [0.35, 2.73, 5.11, 7.49]
    w, yb, h = 2.16, 6.35, 1.15
    mod(ax, xs[0], yb, w, h, "cert_loader.py",
        "读 logon / device /\nfile / email 四类日志\n统一四元组字段")
    mod(ax, xs[1], yb, w, h, "features.py",
        "按用户—天聚合\n14 项特征（频次 6 /\n时间 4 / 资源 4）")
    mod(ax, xs[2], yb, w, h, "models.py",
        "孤立森林 + LOF +\n自编码器，ECDF 归\n一化后等权平均")
    mod(ax, xs[3], yb, w, h, "warn.py",
        "训练期分位定阈值\n连续天合并成告警\n取偏离最大的 3 项")
    for i in range(3):
        arrow(ax, (xs[i] + w + 0.03, yb + h / 2), (xs[i + 1] - 0.03, yb + h / 2))

    # ---------------- 中层：存储 ----------------
    ax.add_patch(FancyBboxPatch(
        (0.20, 4.45), 9.60, 1.10, boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.2, edgecolor=EDGE, facecolor=G3, zorder=2))
    ax.text(5.0, 5.22, "SQLite　insider.db（db.py：建表 / 旧库迁移 / 读写）",
            ha="center", va="center", fontsize=8.8, weight="bold", zorder=4)
    ax.text(5.0, 4.74,
            "users 1,000 行　daily_features 330,279 行　"
            "daily_scores 330,279 行　alerts 2,895 条",
            ha="center", va="center", fontsize=7.4, zorder=4)
    arrow(ax, (5.0, 6.18), (5.0, 5.57))
    ax.text(4.70, 5.88, "⑤ 入库（INSERT OR REPLACE）", ha="right", va="center",
            fontsize=7.2, zorder=6)
    arrow(ax, (5.0, 4.43), (5.0, 3.97))
    ax.text(4.70, 4.20, "按 date / user_id / level 查询", ha="right", va="center",
            fontsize=7.2, zorder=6)

    # ---------------- 下层：在线看板 ----------------
    band(ax, 0.20, 1.60, 9.60, 2.35,
         "在线看板　app.py（Flask 3.1.3）· Jinja2 模板 · ECharts 5.5.0 本地加载")
    pages = [
        ("风险总览　/", "今日 KPI · 近 14 日\n高危/中危趋势 · 近 7 日\n风险榜前 15 名"),
        ("预警记录　/alerts", "中危及以上、已按\n连续天数合并，附\n命中特征标签"),
        ("用户详情　/user/<id>", "三模型分走势 +\n单特征走势 +\n该用户告警"),
        ("手动检测　/manual", "录入 14 项特征\n即时算综合分与\n级别（答辩演示）"),
    ]
    yb2, h2 = 1.78, 1.62
    for i, (t, s) in enumerate(pages):
        mod(ax, xs[i], yb2, w, h2, t, s, sub_y=0.80)

    # ---------------- 底部：配置与入口 ----------------
    ax.add_patch(FancyBboxPatch(
        (0.20, 0.35), 9.60, 0.90, boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=0.9, edgecolor=EDGE, facecolor=G1, linestyle=":", zorder=2))
    ax.text(5.0, 0.91,
            "config.py　数据源 / 训练期截止日 / 阈值分位 / 榜单窗口 / 告警连续天数",
            ha="center", va="center", fontsize=7.6, zorder=4)
    ax.text(5.0, 0.60,
            "run_daily.py　命令行入口：--source　--db　--bundle",
            ha="center", va="center", fontsize=7.6, zorder=4)

    fig.savefig(OUT / "fig5_1_modules.png", dpi=DPI, bbox_inches="tight",
                pad_inches=0.05, facecolor="white")
    plt.close(fig)
    print(f"  已保存 {OUT / 'fig5_1_modules.png'}")


if __name__ == "__main__":
    draw()
