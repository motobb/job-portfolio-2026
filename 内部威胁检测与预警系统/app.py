# -*- coding: utf-8 -*-
"""Flask 看板：风险总览 / 预警记录 / 用户详情 / 手动录入检测。

启动：
    python app.py
然后浏览器打开 http://127.0.0.1:5000
首次启动若库里没数据，会自动用模拟数据跑一遍流水线（约 10 秒）。
"""

import sys
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, render_template, request

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import config
from src import db
from src.features import FEATURE_CN, FEATURE_COLUMNS, FEATURE_DIMENSION
from src.models import MODEL_CN, SCORE_COLUMNS, ModelBundle
from src.warn import LEVEL_CN, explain_features, grade_level

app = Flask(
    __name__,
    template_folder=str(BASE / "web" / "templates"),
    static_folder=str(BASE / "web" / "static"),
)
app.jinja_env.filters["level_cn"] = lambda x: LEVEL_CN.get(x, x)
app.jinja_env.filters["feature_cn"] = lambda x: FEATURE_CN.get(x, x)
app.json.ensure_ascii = False        # 接口直接返回中文，便于调试和演示

_bundle = None
_bundle_mtime = None


def get_bundle() -> ModelBundle:
    """按文件修改时间缓存模型包：bundle 落盘后自动重载，不必重启进程。

    之前是「加载一次就一直用」，而 insider.db 每次请求都现读，
    于是 bundle 重训后页面上会出现「榜单是新的、阈值是旧的」这种不一致。
    每次请求只做一次 stat()，mtime 变了才重新反序列化。
    """
    global _bundle, _bundle_mtime
    path = Path(config.BUNDLE_PATH)
    try:
        mtime = path.stat().st_mtime
    except OSError:
        mtime = None
    if _bundle is None or mtime != _bundle_mtime:
        _bundle = ModelBundle.load(config.BUNDLE_PATH)
        _bundle_mtime = mtime
    return _bundle


def ensure_data():
    """库里没数据就先用模拟数据跑一遍，保证打开就能看。"""
    if not config.DB_PATH.exists():
        print("[启动] 数据库不存在，先跑一遍流水线（模拟数据）...")
        from src.pipeline import run
        run()
        return
    db.init_db(config.DB_PATH)
    if db.latest_date(config.DB_PATH) is None:
        print("[启动] 库里没有检测数据，先跑一遍流水线（模拟数据）...")
        from src.pipeline import run
        run()


@app.context_processor
def inject_globals():
    """所有模板可用的公共变量：数据源、时间范围、阈值。"""
    b = get_bundle()
    return {
        "source_name": "CERT r4.2" if config.DATA_SOURCE == "cert" else "模拟日志",
        "bundle_meta": b.meta,
        "high_th": round(b.meta.get("high_threshold", 0.99), 3),
        "medium_th": round(b.meta.get("medium_threshold", 0.95), 3),
        "rank_window": config.RANK_WINDOW_DAYS,
        "alert_streak": config.ALERT_STREAK_DAYS,
        # 侧边导航跳转时带上当前回溯日期，避免「总览看 2010-07-09、点预警记录跳到 2011-05」的错位
        "nav_date": request.args.get("date") or "",
    }


# ============================================================
# 1. 风险总览
# ============================================================
@app.route("/")
def dashboard():
    date = request.args.get("date") or db.latest_date(config.DB_PATH)
    kpi = db.kpi_summary(config.DB_PATH, date) if date else {
        "scored": 0, "high": 0, "medium": 0, "alerts": 0, "top_score": 0}
    trend = db.score_trend(config.DB_PATH, days=14, end_date=date)
    ranking = db.risk_ranking(config.DB_PATH, date, limit=15,
                              window_days=config.RANK_WINDOW_DAYS) if date else pd.DataFrame()
    all_dates = db.score_trend(config.DB_PATH, days=999)["date"].tolist() if date else []

    trend_json = {
        "dates": trend["date"].tolist(),
        "high": trend["high_cnt"].fillna(0).astype(int).tolist(),
        "medium": trend["medium_cnt"].fillna(0).astype(int).tolist(),
    }
    return render_template(
        "dashboard.html", nav="dashboard", date=date, kpi=kpi,
        ranking=ranking, trend_json=trend_json, all_dates=all_dates[::-1],
    )


# ============================================================
# 2. 预警记录
# ============================================================
@app.route("/alerts")
def alerts():
    level = request.args.get("level", "")
    # 与总览页同一日期口径：从总览页「预警记录」进来时带上 date，只看到这一天的历史
    as_of = request.args.get("date") or db.latest_date(config.DB_PATH)
    rows = db.alerts_list(config.DB_PATH, level=level or None, limit=300, end_date=as_of)
    counts = db.alert_counts(config.DB_PATH, end_date=as_of)
    return render_template("alerts.html", nav="alerts", alerts=rows,
                           level=level, counts=counts, as_of=as_of)


# ============================================================
# 3. 用户详情
# ============================================================
@app.route("/user/<user_id>")
def user_detail(user_id):
    # 从风险榜/告警列表点进来时会带上峰值日，详情页据此回溯到那一段
    end_date = request.args.get("date") or None
    series = db.user_series(config.DB_PATH, user_id, end_date=end_date)
    rows = db.alerts_list(config.DB_PATH, user_id=user_id, limit=50, end_date=end_date)
    if series.empty:
        return render_template("user.html", nav="dashboard", user_id=user_id,
                               series=pd.DataFrame(), alerts=rows, chart_json={})

    # 单特征走势默认选「窗口内波动最大」的那一项——默认给 F1 往往是一条平线，
    # 分析师还得自己一个个下拉试，等于没帮他省事
    span = (series[FEATURE_COLUMNS].max() - series[FEATURE_COLUMNS].min())
    default_feature = str(span.idxmax()) if not span.empty else FEATURE_COLUMNS[0]

    chart_json = {
        "dates": series["date"].tolist(),
        "score": series["score"].round(3).tolist(),
        "score_if": series["score_if"].round(3).tolist(),
        "score_lof": series["score_lof"].round(3).tolist(),
        "score_ae": series["score_ae"].round(3).tolist(),
        "features": {c: series[c].round(2).tolist() for c in FEATURE_COLUMNS},
        "feature_cn": FEATURE_CN,
        "feature_list": FEATURE_COLUMNS,
        "default_feature": default_feature,
    }
    last = series.iloc[-1]
    return render_template("user.html", nav="dashboard", user_id=user_id,
                           series=series, alerts=rows, chart_json=chart_json,
                           last=last, window_start=series["date"].iloc[0],
                           window_end=series["date"].iloc[-1])


# ============================================================
# 4. 手动录入检测（答辩现场演示用）
# ============================================================
@app.route("/manual", methods=["GET", "POST"])
def manual():
    bundle = get_bundle()
    defaults = {c: round(float(bundle.global_mean[c]), 2) for c in FEATURE_COLUMNS}
    result = None

    if request.method == "POST":
        values = {}
        for c in FEATURE_COLUMNS:
            raw = (request.form.get(c) or "").strip()
            try:
                values[c] = float(raw) if raw else defaults[c]
            except ValueError:
                values[c] = defaults[c]

        user_id = (request.form.get("user_id") or "").strip() or "MANUAL"
        scores = bundle.score_vector(values)
        level = grade_level(scores["score"],
                            bundle.meta.get("high_threshold", 0.99),
                            bundle.meta.get("medium_threshold", 0.95))
        mean, std, baseline_name = bundle.user_baseline(user_id)
        row = pd.Series(values)
        hits = explain_features(row, mean, std)

        result = {
            "user_id": user_id,
            "values": values,
            "scores": scores,
            "level": level,
            "hits": hits,
            "baseline_name": baseline_name,
        }
        defaults = {c: values[c] for c in FEATURE_COLUMNS}

    groups = {}
    for c in FEATURE_COLUMNS:
        groups.setdefault(FEATURE_DIMENSION[c], []).append({
            "code": c, "name": FEATURE_CN[c], "default": defaults[c]})

    return render_template("manual.html", nav="manual", groups=groups,
                           result=result, model_cn=MODEL_CN)


# ============================================================
# 5. 简单 JSON 接口（论文里写「系统提供数据接口」时有据可查）
# ============================================================
@app.route("/api/risk-ranking")
def api_ranking():
    date = request.args.get("date") or db.latest_date(config.DB_PATH)
    df = db.risk_ranking(config.DB_PATH, date, limit=int(request.args.get("limit", 20)),
                         window_days=int(request.args.get("days", config.RANK_WINDOW_DAYS)))
    return jsonify(df.to_dict(orient="records"))


@app.route("/api/trend")
def api_trend():
    return jsonify(db.score_trend(config.DB_PATH,
                                  days=int(request.args.get("days", 14)),
                                  end_date=request.args.get("date") or None)
                   .to_dict(orient="records"))


if __name__ == "__main__":
    ensure_data()
    print("=" * 64)
    print(f"内部威胁检测与预警系统 · 看板已启动")
    print(f"  打开 http://{config.FLASK_HOST}:{config.FLASK_PORT}")
    print("=" * 64)
    app.run(host=config.FLASK_HOST, port=config.FLASK_PORT, debug=config.FLASK_DEBUG)