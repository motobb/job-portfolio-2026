# -*- coding: utf-8 -*-
"""论文数据类插图（图 4.2 / 6.1 / 6.2 / 6.3）。

黑白打印可辨的三条改造原则：
  1. 颜色一律换成灰度 + 不同线型（实线/虚线/点划线/点线）双编码，不靠颜色区分；
  2. 图内不写标题（学校规范：图名放图下方，由 Word 题注「图 6.1 …」给出）；
  3. 图例里的 AP 取 5 种子均值，与表 6.2 严格对齐。

运行：
    cd D:\\毕业论文平台
    python experiments/fig_data.py

产出：experiments/figures/thesis/*.png（300 dpi）
缓存：experiments/pr_seeds.pkl（5 种子 PR 结果，删掉即重算）
"""

import pickle
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import MultipleLocator
from sklearn.metrics import average_precision_score, precision_recall_curve
from sklearn.preprocessing import StandardScaler

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

import config
from src.features import FEATURE_COLUMNS, FEATURE_CN, extract_daily_features
from src.models import ECDFNormalizer, make_detectors
from src.pipeline import load_logs, split_dates

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "sans-serif"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.linewidth"] = 0.9

OUT = BASE / "experiments" / "figures" / "thesis"
OUT.mkdir(parents=True, exist_ok=True)
EXP = BASE / "experiments"
DPI = 300
SEEDS = [0, 1, 2, 3, 4]

# 四模型：线型 + 灰度双编码；集成最重要 → 最粗最黑
STYLE = {
    "ensemble":    ("集成（三者均值）", "#000000", "-",  2.6),
    "iforest":     ("孤立森林",         "#000000", "--", 1.6),
    "autoencoder": ("自编码器",         "#6E6E6E", "-.", 1.7),
    "lof":         ("LOF",              "#6E6E6E", ":",  2.0),
}

# 表 6.2 的模型名 → 内部键
TAB_NAME = {"ensemble": "综合分（三模型均值）", "iforest": "孤立森林",
            "lof": "LOF", "autoencoder": "自编码器"}


def save(fig, name):
    path = OUT / name
    fig.savefig(path, dpi=DPI, bbox_inches="tight", pad_inches=0.04,
                facecolor="white")
    plt.close(fig)
    print(f"  已保存 {path.name}")


def prepare():
    logs = load_logs()
    feats = extract_daily_features(logs)
    train_dates, detect_dates = split_dates(
        logs["date"], config.TRAIN_RATIO, getattr(config, "TRAIN_END_DATE", None))
    train_feats = feats[feats.index.get_level_values("date").isin(train_dates)]
    counts = train_feats.groupby(level="user_id").size()
    keep = counts[counts >= config.MIN_TRAIN_DAYS].index
    train_feats = train_feats[
        train_feats.index.get_level_values("user_id").isin(keep)]
    detect_feats = feats[feats.index.get_level_values("date").isin(detect_dates)]
    users = logs.groupby("user_id")["true_label"].max().reset_index()
    return feats, train_feats, detect_feats, users


# --------------------------------------------------------------- 图 6.1 素材
def pr_seeds(train_feats, detect_feats, users):
    """5 个种子各跑一遍，返回 {seed: {model: (recall, precision, ap)}}。"""
    cache = EXP / "pr_seeds.pkl"
    if cache.exists():
        with open(cache, "rb") as f:
            print(f"  复用缓存 {cache.name}")
            return pickle.load(f)

    user_true = users.set_index("user_id")["true_label"]
    idx = detect_feats.index.to_frame(index=False)
    result = {}
    for seed in SEEDS:
        scaler = StandardScaler()
        Xtr = scaler.fit_transform(train_feats[FEATURE_COLUMNS].values)
        Xde = scaler.transform(detect_feats[FEATURE_COLUMNS].values)
        out, norms = {}, []
        for key, det in make_detectors(config.CONTAMINATION, seed=seed).items():
            det.fit(Xtr)
            norm = ECDFNormalizer(det.raw_score(Xtr)).transform(det.raw_score(Xde))
            out[key] = norm
            norms.append(norm)
        out["ensemble"] = np.mean(norms, axis=0)

        result[seed] = {}
        for key, norm in out.items():
            df = idx.copy()
            df["s"] = norm
            agg = df.groupby("user_id")["s"].max().reset_index()
            agg["y"] = agg["user_id"].map(user_true).fillna(0).astype(int)
            p, r, _ = precision_recall_curve(agg["y"], agg["s"])
            ap = average_precision_score(agg["y"], agg["s"])
            result[seed][key] = (r, p, float(ap))
        print(f"  种子 {seed} 完成")
    with open(cache, "wb") as f:
        pickle.dump(result, f)
    return result


# --------------------------------------------------------------- 图 4.2
def fig_4_2(feats, train_dates, detect_dates, uid="FMG0527",
            col="F12_unique_resources"):
    train_dates = pd.to_datetime(train_dates)
    detect_dates = pd.to_datetime(detect_dates)
    df = feats.reset_index()
    df["date"] = pd.to_datetime(df["date"])
    sub = df[df["user_id"] == uid].sort_values("date")

    tr = sub[sub["date"].isin(train_dates)][col].values
    mu, sd = tr.mean(), tr.std()
    det = sub[sub["date"].isin(detect_dates)].copy()
    det["z"] = (det[col] - mu) / sd
    ytop = det[col].max() * 1.35

    fig, ax = plt.subplots(figsize=(6.3, 3.5))
    # 基带 μ±2σ
    ax.axhspan(mu - 2 * sd, mu + 2 * sd, color="#E8E8E8", zorder=0,
               label="个人基线 μ ± 2σ")
    ax.axhline(mu, color="#666666", lw=1.1, ls="--", zorder=1)
    # z = 6 判定线：越过它才算异常日
    z6 = mu + 6 * sd
    ax.axhline(z6, color="#999999", lw=0.9, ls=(0, (2, 2)), zorder=1)

    # 训练期：浅灰细点
    a = sub[sub["date"].isin(train_dates)]
    ax.plot(a["date"], a[col], ls="none", marker="o", ms=2.6,
            mfc="#808080", mec="none", zorder=2, label="训练期日值")
    # 检测期：深色点
    ax.plot(det["date"], det[col], ls="none", marker="o", ms=2.8,
            mfc="#333333", mec="none", zorder=3, label="检测期日值")

    # 异常日：z > 6 加黑标出
    ab = det[det["z"] > 6].sort_values(col).reset_index(drop=True)
    ax.plot(ab["date"], ab[col], ls="none", marker="o", ms=6.5,
            mfc="#000000", mec="#000000", zorder=5, label="异常日（z > 6）")
    # 按数值升序：最低的标在点下方、次低的标在点上方，避免与相邻点交叉
    for k, r in ab.iterrows():
        up = (k % 2 == 1)
        ax.annotate(f"z = {r['z']:.1f}", xy=(r["date"], r[col]),
                    xytext=(0, 13 if up else -19), textcoords="offset points",
                    ha="center", va="bottom" if up else "top",
                    fontsize=7.4, color="#000000", zorder=6)

    # 训练期 / 检测期 分界
    ax.axvline(train_dates.max(), color="#444444", lw=0.9, ls=(0, (4, 3)),
               zorder=4)
    ytop = det[col].max() * 1.35
    ax.set_ylim(0, ytop)
    # 两段说明放顶部留白（异常点最高约 0.78·ytop，标注再上 13pt 仍不碰）
    ax.text(mdates.date2num(train_dates.min()) + 4, ytop * 0.965,
            "训练期（仅用于建基线）", fontsize=7.2, color="#555555", va="top")
    ax.text(mdates.date2num(detect_dates.min()) + 8, ytop * 0.965,
            "检测期（只打分，不更新基线）", fontsize=7.2, color="#555555",
            va="top")
    # z = 6 判定线标注（放在检测期起点上方，避开右侧数据点与顶部说明）
    ax.text(mdates.date2num(detect_dates.min()) + 10, z6 + ytop * 0.015,
            f"z = 6 判定线（μ + 6σ = {z6:.2f}）", fontsize=7.2, color="#666666",
            ha="left", va="bottom", zorder=6,
            bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none"))

    ax.set_xlabel("日期")
    ax.set_ylabel(f"{FEATURE_CN[col]}（{col.split('_')[0]}）")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=2))
    ax.grid(alpha=0.22, lw=0.6)
    ax.legend(fontsize=7.2, loc="center left", frameon=True, framealpha=0.93,
              ncol=1, handletextpad=0.5)
    # μ / σ 贴在基带左上方（那里是留白，不与图例、异常标注、数据点冲突）
    ax.text(mdates.date2num(train_dates.min()) + 4,
            mu + 2 * sd + ytop * 0.030,
            f"μ = {mu:.2f}　σ = {sd:.2f}（训练期）",
            fontsize=7.6, color="#333333", ha="left", va="bottom", zorder=6)
    fig.autofmt_xdate(rotation=0, ha="center")
    fig.tight_layout()
    save(fig, "fig4_2_baseline.png")


# --------------------------------------------------------------- 图 6.1
def fig_6_1(pr):
    """AP 数值取 seeds_results.csv（与表 6.2 同源），曲线取 AP 最接近均值的种子。"""
    tab = pd.read_csv(EXP / "seeds_results.csv", encoding="utf-8-sig")
    fig, ax = plt.subplots(figsize=(5.6, 4.0))
    order = ["ensemble", "iforest", "autoencoder", "lof"]
    for key in order:
        label, color, ls, lw = STYLE[key]
        s = tab[tab["模型"] == TAB_NAME[key]].sort_values("种子")
        aps = s["PR-AUC"]
        rep = int(s.iloc[int(np.argmin(np.abs(aps.values - aps.mean())))]["种子"])
        r, p, _ = pr[rep][key]
        # 注意：必须用 pandas 的 std（ddof=1），与表 6.2 口径一致
        ax.plot(r, p, color=color, ls=ls, lw=lw,
                label=f"{label}  AP = {aps.mean():.3f} ± {aps.std():.3f}",
                zorder=5 if key == "ensemble" else 3)

    ax.axhline(0.07, color="#999999", ls=(0, (1, 2)), lw=1.2, zorder=1)
    ax.text(0.995, 0.082, "随机基线 0.07", ha="right", va="bottom",
            fontsize=7.6, color="#666666", zorder=6,
            bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none",
                      alpha=0.9))

    ax.set_xlabel("召回率 Recall")
    ax.set_ylabel("精确率 Precision")
    ax.set_xlim(0, 1.0)
    ax.set_ylim(0, 1.02)
    ax.xaxis.set_major_locator(MultipleLocator(0.2))
    ax.yaxis.set_major_locator(MultipleLocator(0.2))
    ax.grid(alpha=0.22, lw=0.6)
    # 右上角空着（precision 最高仅 0.67），图例放这里不压曲线
    ax.legend(fontsize=7.2, loc="upper right", frameon=True, framealpha=0.95,
              handlelength=2.6, borderpad=0.5, labelspacing=0.45)
    fig.tight_layout()
    save(fig, "fig6_1_pr.png")


# --------------------------------------------------------------- 图 6.2
def _subset_label(s):
    if s.startswith("去掉维度："):
        return "整维：" + s.split("：")[1]
    if s.startswith("去掉 F"):
        col = s.split("去掉 ")[1]
        return f"去掉 {col.split('_')[0]}　{FEATURE_CN[col]}"
    return s


def fig_6_2():
    df = pd.read_csv(EXP / "ablation_seeds.csv", encoding="utf-8-sig")
    df = df[df["模型"] == "集成（三者均值）"]
    g = df.groupby("特征子集")["PR-AUC"].agg(["mean", "std", "count"])
    base = g.loc["全量 14 项（基线）", "mean"]
    g["delta"] = g["mean"] - base
    g = g.sort_values("delta")
    noise = 0.0183

    labels = [_subset_label(s) for s in g.index]
    vals = g["delta"].values
    errs = g["std"].fillna(0).values

    fig, ax = plt.subplots(figsize=(6.3, 5.0))
    y = np.arange(len(vals))

    # 噪声带 ±0.0183
    ax.axvspan(-noise, noise, color="#EDEDED", zorder=0)
    ax.axvline(0, color="#333333", lw=1.0, zorder=2)
    for x in (-noise, noise):
        ax.axvline(x, color="#888888", lw=0.9, ls=(0, (3, 2)), zorder=2)

    colors = ["#000000" if abs(v) > noise else "#B0B0B0" for v in vals]
    ax.barh(y, vals, height=0.66, color=colors, edgecolor="#222222",
            linewidth=0.7, xerr=errs, error_kw=dict(elinewidth=0.8,
                                                    ecolor="#555555",
                                                    capsize=2.2), zorder=3)

    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=7.6)
    ax.set_xlabel("ΔPR-AUC（去掉后减去全量基线）")
    ax.set_xlim(-0.128, 0.050)
    ax.set_ylim(-1.25, len(vals) - 0.35)
    ax.invert_yaxis()

    # 数值标在条端外侧；加白底遮住穿过的误差线，避免文字被横线割开
    for i, (v, e) in enumerate(zip(vals, errs)):
        off = -0.0022 if v < 0 else 0.0022
        ax.text(v + off, i, f"{v:+.4f}", va="center",
                ha="right" if v < 0 else "left", fontsize=6.8, color="#111111",
                zorder=6,
                bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none"))

    ax.text(noise + 0.0035, -0.78, f"噪声带 ±{noise}", fontsize=7.0,
            color="#555555", va="center", ha="left")
    ax.grid(alpha=0.18, axis="x", lw=0.6)
    ax.set_axisbelow(True)
    fig.tight_layout()
    save(fig, "fig6_2_ablation.png")


# --------------------------------------------------------------- 图 6.3
def fig_6_3():
    df = pd.read_csv(EXP / "threshold_sweep.csv", encoding="utf-8-sig")
    df = df.sort_values("中危分位")

    q = df["中危分位"].values
    daily = df["日均告警段"].values
    recall = df["内鬼召回率"].values

    fig, ax1 = plt.subplots(figsize=(5.9, 3.8))
    l1, = ax1.plot(q, daily, color="#000000", ls="-", lw=2.0, marker="o",
                   ms=5.5, mfc="#000000", mec="#000000",
                   label="日均告警段（左轴）", zorder=4)
    ax1.set_xlabel("中危分位数阈值")
    ax1.set_ylabel("日均告警段")
    ax1.set_ylim(0, max(daily) * 1.15)
    ax1.grid(alpha=0.20, lw=0.6)

    ax2 = ax1.twinx()
    l2, = ax2.plot(q, recall, color="#555555", ls="--", lw=1.8, marker="s",
                   ms=5.0, mfc="white", mec="#555555", mew=1.2,
                   label="内鬼召回率（右轴）", zorder=4)
    ax2.set_ylabel("内鬼召回率")
    ax2.set_ylim(0, 1.08)

    # 本文采用点：中危分位 0.95
    use_q = 0.95
    ax1.axvline(use_q, color="#222222", lw=1.0, ls=(0, (5, 3)), zorder=1)
    i = int(np.argmin(np.abs(q - use_q)))
    ax1.plot([q[i]], [daily[i]], ls="none", marker="o", ms=13.5,
             mfc="none", mec="#000000", mew=1.5, zorder=6)
    ax2.plot([q[i]], [recall[i]], ls="none", marker="s", ms=12.5,
             mfc="none", mec="#000000", mew=1.5, zorder=6)
    ax1.text(0.893, max(daily) * 0.78, "本文采用\n（中危分位 0.95）",
             fontsize=7.2, ha="left", va="center", zorder=7,
             bbox=dict(boxstyle="round,pad=0.30", fc="white", ec="#999999",
                       lw=0.6))

    ax1.set_xlim(q.min() - 0.012, q.max() + 0.012)
    ax1.set_xticks(q)
    ax1.set_xticklabels([f"{v:.2f}" for v in q])
    lines = [l1, l2]
    ax1.legend(lines, [l.get_label() for l in lines], fontsize=7.8,
               loc="lower left", frameon=True, framealpha=0.94)
    fig.tight_layout()
    save(fig, "fig6_3_threshold.png")


def main():
    print("准备数据 ...")
    feats, train_feats, detect_feats, users = prepare()
    train_dates, detect_dates = split_dates(
        load_logs()["date"], config.TRAIN_RATIO,
        getattr(config, "TRAIN_END_DATE", None))
    print(f"  训练期 {len(train_feats)} 条 / 检测期 {len(detect_feats)} 条")

    print("图 4.2 个人基线与偏离 ...")
    fig_4_2(feats, train_dates, detect_dates)

    print("图 6.1 PR 曲线（5 种子）...")
    pr = pr_seeds(train_feats, detect_feats, users)
    fig_6_1(pr)

    print("图 6.2 消融条形图 ...")
    fig_6_2()

    print("图 6.3 阈值—告警量 ...")
    fig_6_3()
    print(f"\n全部完成，输出目录：{OUT}")


if __name__ == "__main__":
    main()
