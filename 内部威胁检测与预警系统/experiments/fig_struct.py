# -*- coding: utf-8 -*-
"""论文结构类插图（图 1.1 / 3.1 / 3.2 / 3.3 / 4.1 / 4.3）。

特点：
  - 纯几何绘制，灰阶填充 + 实线边框，黑白打印不糊；
  - 图内不写标题（学校规范要求图名放图下方，由 Word 题注给）；
  - 全部按实际实现画（表名、字段名、阈值都来自源码与数据库）。

运行：
    cd D:\\毕业论文平台
    python experiments/fig_struct.py

产出：experiments/figures/thesis/*.png（300 dpi）
"""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Circle, Ellipse, Rectangle

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False

OUT = Path(__file__).resolve().parents[1] / "experiments" / "figures" / "thesis"
OUT.mkdir(parents=True, exist_ok=True)

G1, G2, G3, G4 = "#F7F7F7", "#EDEDED", "#DFDFDF", "#CFCFCF"
EDGE = "#222222"
DPI = 300


def canvas(w_in, h_in, xmax=10.0, ymax=7.0):
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    fig.subplots_adjust(left=0.005, right=0.995, top=0.995, bottom=0.005)
    return fig, ax


def box(ax, x, y, w, h, text, fc=G1, fs=8.5, lw=1.0, ls="-", r=0.05, zorder=2):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle=f"round,pad=0.015,rounding_size={r}",
        linewidth=lw, edgecolor=EDGE, facecolor=fc, linestyle=ls, zorder=zorder))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            zorder=zorder + 1, linespacing=1.55)


def band(ax, x, y, w, h, title, subs, fc, fs=9.0, sub_fs=8.0, sub_h=0.82):
    """一个分层带：左上角层名 + 若干个并列子模块。"""
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
        linewidth=1.2, edgecolor=EDGE, facecolor=fc, zorder=2))
    ax.text(x + 0.16, y + h - 0.26, title, ha="left", va="center",
            fontsize=fs, weight="bold", zorder=4)
    n = len(subs)
    gap = 0.12
    ww = (w - 0.32 - gap * (n - 1)) / n
    for i, s in enumerate(subs):
        sx = x + 0.16 + i * (ww + gap)
        ax.add_patch(FancyBboxPatch(
            (sx, y + 0.16), ww, sub_h,
            boxstyle="round,pad=0.01,rounding_size=0.04",
            linewidth=0.8, edgecolor="#555555", facecolor="white", zorder=3))
        # sub_fs 可为标量（统一字号）或序列（逐个子框指定，给长文字单独降号用）
        fsi = sub_fs[i] if isinstance(sub_fs, (list, tuple)) else sub_fs
        ax.text(sx + ww / 2, y + 0.16 + sub_h / 2, s, ha="center", va="center",
                fontsize=fsi, zorder=4, linespacing=1.5)


def arrow(ax, p1, p2, ls="-", lw=1.0, style="-|>", rad=0.0, color=EDGE):
    ax.add_patch(FancyArrowPatch(
        p1, p2, arrowstyle=style, mutation_scale=11, linewidth=lw, color=color,
        linestyle=ls, shrinkA=1.2, shrinkB=1.2,
        connectionstyle=f"arc3,rad={rad}", zorder=1))


def save(fig, name):
    path = OUT / name
    fig.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.06,
                facecolor="white")
    plt.close(fig)
    print(f"  已保存 {path.name}")


# --------------------------------------------------------------- 图 1.1
def fig_1_1():
    fig, ax = canvas(6.0, 4.1, 10, 7.0)
    layers = [
        ("数据接入层", "日志读取与字段映射\nlogon.csv ／ device.csv ／ file.csv", G1),
        ("特征计算层", "用户—天 14 维行为特征\n频次 6 项 ｜ 时间 4 项 ｜ 资源 4 项", G2),
        ("异常检测算法层", "孤立森林 ｜ LOF ｜ 自编码器\n→ 分位数归一化 → 综合分", G3),
        ("预警与可视化层", "风险分级 ｜ 告警段合并 ｜ 命中特征解释\nWeb 页面展示", G4),
    ]
    y0, h, gap = 5.55, 1.18, 0.42
    for i, (name, content, fc) in enumerate(layers):
        y = y0 - i * (h + gap)
        ax.add_patch(FancyBboxPatch(
            (0.75, y), 8.5, h, boxstyle="round,pad=0.02,rounding_size=0.07",
            linewidth=1.2, edgecolor=EDGE, facecolor=fc, zorder=2))
        ax.text(1.0, y + h / 2, name, ha="left", va="center",
                fontsize=10, weight="bold", zorder=3)
        ax.text(4.35, y + h / 2, content, ha="left", va="center",
                fontsize=8.5, zorder=3, linespacing=1.6)
        if i < len(layers) - 1:
            arrow(ax, (5.0, y), (5.0, y - gap))
    save(fig, "fig1_1_arch.png")


# --------------------------------------------------------------- 图 3.1
def _actor(ax, x, y, label):
    ax.add_patch(Circle((x, y + 0.62), 0.15, fill=False, lw=1.1,
                        edgecolor=EDGE, zorder=3))
    ax.plot([x, x], [y + 0.47, y + 0.12], color=EDGE, lw=1.1, zorder=3)
    ax.plot([x - 0.26, x + 0.26], [y + 0.36, y + 0.36], color=EDGE, lw=1.1, zorder=3)
    ax.plot([x, x - 0.2], [y + 0.12, y - 0.22], color=EDGE, lw=1.1, zorder=3)
    ax.plot([x, x + 0.2], [y + 0.12, y - 0.22], color=EDGE, lw=1.1, zorder=3)
    ax.text(x, y - 0.5, label, ha="center", va="center", fontsize=9)


def fig_3_1():
    fig, ax = canvas(6.0, 4.0, 10, 6.6)
    ax.add_patch(Rectangle((2.15, 0.55), 5.7, 5.5, fill=False, lw=1.1,
                           edgecolor=EDGE, zorder=1))
    ax.text(5.0, 5.83, "内部威胁检测与预警系统", ha="center", va="center",
            fontsize=9.5, weight="bold")
    cases = ["查看风险榜与分值趋势", "查看告警列表与详情", "回溯用户行为曲线",
             "手动打分试算", "导入日志并触发流水线", "维护模型与阈值参数"]
    ys = [5.05, 4.22, 3.39, 2.56, 1.73, 0.95]
    cx, ew, eh = 5.0, 3.35, 0.52
    for t, y in zip(cases, ys):
        ax.add_patch(Ellipse((cx, y), ew, eh, facecolor=G1, edgecolor=EDGE,
                             lw=1.0, zorder=2))
        ax.text(cx, y, t, ha="center", va="center", fontsize=8.5, zorder=3)

    _actor(ax, 1.0, 3.75, "安全分析师")
    _actor(ax, 9.0, 2.95, "系统管理员")
    for y in ys[:4]:
        ax.plot([1.28, cx - ew / 2], [4.11, y], color=EDGE, lw=0.9, zorder=1)
    for y in [ys[3], ys[4], ys[5]]:
        ax.plot([8.72, cx + ew / 2], [3.31, y], color=EDGE, lw=0.9, zorder=1)
    save(fig, "fig3_1_usecase.png")


# --------------------------------------------------------------- 图 3.2
def fig_3_2():
    fig, ax = canvas(6.0, 5.3, 10, 8.6)
    bx, bw, bh = 0.3, 6.9, 1.62
    ys = [6.55, 4.75, 2.95, 1.15]
    band(ax, bx, ys[0], bw, bh, "数据接入层",
         ["日志适配器\nlogon / device / file", "字段映射与类型规整\ndate / user / action",
          "真值标签隔离\n仅评估使用"], G1)
    band(ax, bx, ys[1], bw, bh, "特征计算层",
         ["频次类特征\nF1–F6", "时间类特征\nF7–F10", "资源类特征\nF11–F14"], G2)
    band(ax, bx, ys[2], bw, bh, "异常检测算法层",
         ["孤立森林\n100 棵树", "LOF\nk = 20，全量拟合", "自编码器\n14-8-14"], G3)
    band(ax, bx, ys[3], bw, bh, "预警与可视化层",
         ["阈值分级\n0.947 / 0.894", "告警段合并\n噪声抑制",
          "命中特征解释\n|z| 前 3 项", "Web 页面\n榜单/告警/详情"], G4,
         sub_fs=[7.6, 7.6, 7.6, 6.8])
    for i in range(3):
        arrow(ax, (bx + bw / 2, ys[i]), (bx + bw / 2, ys[i + 1] + bh))

    sx, sw = 7.55, 2.15
    ax.add_patch(FancyBboxPatch((sx, ys[3]), sw, ys[0] + bh - ys[3],
                                boxstyle="round,pad=0.02,rounding_size=0.06",
                                linewidth=1.1, edgecolor=EDGE, facecolor="white",
                                linestyle="--", zorder=2))
    ax.text(sx + sw / 2, ys[0] + bh - 0.30, "SQLite 存储", ha="center",
            va="center", fontsize=8.8, weight="bold", zorder=3)
    tables = [("users", "用户与真值标签"), ("daily_features", "用户—天特征"),
              ("daily_scores", "三模型分与级别"), ("alerts", "告警段与解释")]
    ty = ys[0] + bh - 0.95
    for name, desc in tables:
        ax.add_patch(FancyBboxPatch((sx + 0.15, ty - 0.62), sw - 0.3, 0.58,
                                    boxstyle="round,pad=0.01,rounding_size=0.04",
                                    linewidth=0.7, edgecolor="#666666",
                                    facecolor=G1, zorder=3))
        ax.text(sx + sw / 2, ty - 0.19, name, ha="center", va="center",
                fontsize=7.4, zorder=4)
        ax.text(sx + sw / 2, ty - 0.44, desc, ha="center", va="center",
                fontsize=7.0, color="#444444", zorder=4)
        ty -= 0.90
    for yy in (ys[1] + bh / 2, ys[2] + bh / 2, ys[3] + bh / 2):
        arrow(ax, (bx + bw + 0.02, yy), (sx - 0.02, yy), ls="--", lw=0.9)
    save(fig, "fig3_2_arch_detail.png")


# --------------------------------------------------------------- 图 3.3
def _table(ax, x, y, w, h, name, rows):
    ax.add_patch(Rectangle((x, y), w, h, facecolor="white", edgecolor=EDGE,
                           lw=1.1, zorder=2))
    ax.add_patch(Rectangle((x, y + h - 0.42), w, 0.42, facecolor=G2,
                           edgecolor=EDGE, lw=1.1, zorder=3))
    ax.text(x + w / 2, y + h - 0.21, name, ha="center", va="center",
            fontsize=8.8, weight="bold", zorder=4)
    step = (h - 0.42 - 0.10) / max(len(rows), 1)
    for i, r in enumerate(rows):
        ax.text(x + 0.14, y + h - 0.42 - 0.05 - step * (i + 0.5), r,
                ha="left", va="center", fontsize=7.4, zorder=4)


def fig_3_3():
    fig, ax = canvas(6.6, 4.3, 11.0, 6.8)
    _table(ax, 0.20, 4.30, 2.45, 1.55, "users",
           ["user_id（PK）", "true_label（仅评估）"])
    _table(ax, 3.50, 4.30, 2.75, 1.55, "daily_features",
           ["date（PK）", "user_id（PK / FK）", "F1 — F14"])
    _table(ax, 7.10, 4.30, 3.35, 1.55, "daily_scores",
           ["date（PK）", "user_id（PK / FK）", "score_if / lof / ae",
            "score、level、phase"])
    _table(ax, 4.20, 0.85, 3.65, 2.25, "alerts",
           ["id（PK）", "user_id（FK）", "date、days", "level、score",
            "features", "created_at"])

    # users 1 : N daily_features（水平短连线，标签置于线上方空白处）
    ax.plot([2.65, 3.50], [5.07, 5.07], color=EDGE, lw=1.0, zorder=5)
    ax.text(3.075, 5.24, "1 : N", ha="center", fontsize=7.4)
    # daily_features 1 : 1 daily_scores
    ax.plot([6.25, 7.10], [5.07, 5.07], color=EDGE, lw=1.0, zorder=5)
    ax.text(6.675, 5.24, "1 : 1", ha="center", fontsize=7.4)
    # daily_scores 1 : N alerts（右侧下行折线，接入 alerts 顶边中部）
    ax.plot([8.60, 8.60, 6.00], [4.30, 3.45, 3.45], color=EDGE, lw=1.0, zorder=5)
    ax.plot([6.00, 6.00], [3.45, 3.10], color=EDGE, lw=1.0, zorder=5)
    ax.text(8.70, 3.85, "1 : N", ha="left", fontsize=7.4)
    # users 1 : N alerts（弱关联，虚线）
    ax.plot([1.425, 1.425, 4.20], [4.30, 2.05, 2.05], color="#777777", lw=0.9,
            linestyle="--", zorder=5)
    ax.text(1.55, 2.18, "1 : N（弱关联）", fontsize=7.0, color="#444444")
    save(fig, "fig3_3_er.png")


# --------------------------------------------------------------- 图 4.1
def fig_4_1():
    fig, ax = canvas(6.6, 3.9, 11.0, 6.5)
    # 原始日志三文件
    for name, y in [("logon.csv", 4.75), ("device.csv", 3.95), ("file.csv", 3.15)]:
        box(ax, 0.50, y, 1.45, 0.62, name, fc=G1, fs=8.2)
        arrow(ax, (1.95, y + 0.31), (2.35, 3.975))
    ax.text(0.20, 4.25, "原始日志", ha="center", va="center", fontsize=8.0,
            rotation=90, color="#444444")

    box(ax, 2.35, 3.45, 2.05, 1.05, "字段映射\n统一为\ndate / user / action", fc=G2, fs=7.6)
    box(ax, 4.75, 3.45, 1.95, 1.05, "按（用户，天）\n聚合\n求和/计数/统计", fc=G3, fs=7.6)
    box(ax, 7.05, 3.45, 1.65, 1.05, "特征宽表\n14 列\n× 用户 × 天", fc=G4, fs=7.6)
    arrow(ax, (4.40, 3.975), (4.75, 3.975))
    arrow(ax, (6.70, 3.975), (7.05, 3.975))

    box(ax, 7.00, 2.35, 1.75, 0.80, "按日期切分\n（2010-05-31）", fc=G2, fs=7.6)
    arrow(ax, (7.875, 3.45), (7.875, 3.15))

    box(ax, 3.90, 1.15, 2.75, 0.85, "训练期\n2010-01-02 ～ 2010-05-31", fc=G1, fs=7.8)
    box(ax, 7.15, 1.15, 2.15, 0.85, "检测期\n2010-06-01 ～ 2011-05-17", fc=G1, fs=7.8)
    arrow(ax, (7.35, 2.35), (6.10, 2.00))
    arrow(ax, (8.20, 2.35), (8.20, 2.00))
    ax.text(5.50, 0.60, "训练期只用于拟合基线与模型；检测期只用于打分与评估，两者按日期严格隔开",
            ha="center", va="center", fontsize=7.6, color="#333333")
    save(fig, "fig4_1_pipeline.png")


# --------------------------------------------------------------- 图 4.3
def fig_4_3():
    fig, ax = canvas(5.6, 4.6, 10, 8.0)
    steps = [
        ("每日综合分", "14 项特征 → 三模型原始分 → 分位数归一化 → 三者均值", G1),
        ("阈值分级", "≥ 0.947 高危 ｜ ≥ 0.894 中危 ｜ 其余为正常（阈值取训练期 99% / 95% 分位）", G2),
        ("连续段合并", "同一用户相邻异常日并为一个告警段，记录起止日期与天数", G3),
        ("噪声抑制", "孤立单日中危丢弃；连续 ≥ 2 天或有高危日则保留", G3),
        ("命中特征计算", "对段内峰值日按 |z| 排序取前 3 项，记录取值、基线、z 值", G4),
        ("入库与展示", "写入 alerts 表 → 风险榜 ／ 告警列表 ／ 用户详情页", G4),
    ]
    x, w, h = 0.6, 8.8, 0.85
    y = 7.05
    for i, (title, desc, fc) in enumerate(steps):
        ax.add_patch(FancyBboxPatch(
            (x, y), w, h, boxstyle="round,pad=0.015,rounding_size=0.05",
            linewidth=1.0, edgecolor=EDGE, facecolor=fc, zorder=2))
        ax.text(x + 0.22, y + h / 2 + 0.16, title, ha="left", va="center",
                fontsize=8.8, weight="bold", zorder=3)
        ax.text(x + 0.22, y + h / 2 - 0.20, desc, ha="left", va="center",
                fontsize=7.6, zorder=3)
        if i < len(steps) - 1:
            arrow(ax, (5.0, y), (5.0, y - 0.30))
        y -= h + 0.30
    save(fig, "fig4_3_alert_flow.png")


def main():
    print("绘制结构类插图 ...")
    fig_1_1()
    fig_3_1()
    fig_3_2()
    fig_3_3()
    fig_4_1()
    fig_4_3()
    print(f"\n全部完成，输出目录：{OUT}")


if __name__ == "__main__":
    main()
