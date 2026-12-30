# -*- coding: utf-8 -*-
"""SQLite 存储层。

四张表：
  users          用户表（含真值标签，只用于评估，不参与训练）
  daily_features 用户×天 14 维特征原始值（看板画趋势用）
  daily_scores   用户×天 三模型分 + 综合分 + 级别 + 阶段
  alerts         预警记录（中危及以上，带命中特征说明）

每天流水线跑一次就是全量刷新；论文里写「预警记录表」时表结构直接照这里写。
"""

import json
import sqlite3
from contextlib import contextmanager

import pandas as pd

from src.features import FEATURE_COLUMNS

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     TEXT PRIMARY KEY,
    true_label  INTEGER DEFAULT 0      -- 1 = 内鬼（仅评估用）
);

CREATE TABLE IF NOT EXISTS daily_features (
    date TEXT NOT NULL,
    user_id TEXT NOT NULL,
    {feature_cols},
    PRIMARY KEY (date, user_id)
);

CREATE TABLE IF NOT EXISTS daily_scores (
    date TEXT NOT NULL,
    user_id TEXT NOT NULL,
    score_if  REAL,
    score_lof REAL,
    score_ae  REAL,
    score     REAL,
    level     TEXT,
    phase     TEXT,                    -- train=基线学习期, detect=检测期
    top_features TEXT,                 -- 命中特征摘要
    PRIMARY KEY (date, user_id)
);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    date TEXT NOT NULL,
    user_id TEXT NOT NULL,
    level TEXT NOT NULL,
    score REAL,
    score_if REAL,
    score_lof REAL,
    score_ae REAL,
    features TEXT,
    days INTEGER DEFAULT 1,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_scores_date ON daily_scores(date);
CREATE INDEX IF NOT EXISTS idx_scores_user ON daily_scores(user_id);
CREATE INDEX IF NOT EXISTS idx_alerts_date ON alerts(date);
CREATE INDEX IF NOT EXISTS idx_alerts_level ON alerts(level);
""".format(feature_cols=",\n    ".join(f"{c} REAL DEFAULT 0" for c in FEATURE_COLUMNS))


@contextmanager
def connect(db_path):
    conn = sqlite3.connect(str(db_path))
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db(db_path):
    with connect(db_path) as conn:
        conn.executescript(SCHEMA)
        # 旧库迁移：alerts 补 days 列（连续天数），已有表不会被 CREATE 影响
        try:
            conn.execute("ALTER TABLE alerts ADD COLUMN days INTEGER DEFAULT 1")
        except sqlite3.OperationalError:
            pass


def reset_tables(db_path):
    """清空业务表（重跑流水线时用，保留表结构）。"""
    with connect(db_path) as conn:
        for t in ("users", "daily_features", "daily_scores", "alerts"):
            conn.execute(f"DELETE FROM {t}")
        try:
            conn.execute("DELETE FROM sqlite_sequence WHERE name='alerts'")
        except sqlite3.OperationalError:
            pass        # 还没插入过数据时 sqlite_sequence 不存在，忽略


def save_users(db_path, users_df):
    with connect(db_path) as conn:
        conn.executemany(
            "INSERT OR REPLACE INTO users(user_id, true_label) VALUES (?, ?)",
            [(str(r.user_id), int(r.true_label)) for r in users_df.itertuples()],
        )


def save_features(db_path, feats: pd.DataFrame):
    df = feats.reset_index()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    cols = ["date", "user_id"] + FEATURE_COLUMNS
    df = df[cols]
    with connect(db_path) as conn:
        conn.executemany(
            f"INSERT OR REPLACE INTO daily_features({','.join(cols)}) "
            f"VALUES ({','.join('?' * len(cols))})",
            df.itertuples(index=False, name=None),
        )


def save_scores(db_path, scores: pd.DataFrame):
    df = scores.reset_index()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["top_features"] = df["top_features"].fillna("—")
    cols = ["date", "user_id", "score_if", "score_lof", "score_ae", "score",
            "level", "phase", "top_features"]
    df = df[cols]
    with connect(db_path) as conn:
        conn.executemany(
            f"INSERT OR REPLACE INTO daily_scores({','.join(cols)}) "
            f"VALUES ({','.join('?' * len(cols))})",
            df.itertuples(index=False, name=None),
        )


def save_alerts(db_path, alerts):
    if not alerts:
        return
    with connect(db_path) as conn:
        conn.executemany(
            "INSERT INTO alerts(date, user_id, level, score, score_if, score_lof, "
            "score_ae, features, days) VALUES (?,?,?,?,?,?,?,?,?)",
            [(a["date"], a["user_id"], a["level"], a["score"], a["score_if"],
              a["score_lof"], a["score_ae"], a["features"],
              int(a.get("days", 1))) for a in alerts],
        )


# ============================================================
# 查询（Flask 用）
# ============================================================
def _read(query, db_path, params=()):
    with connect(db_path) as conn:
        return pd.read_sql_query(query, conn, params=params)


def latest_date(db_path):
    df = _read("SELECT MAX(date) AS d FROM daily_scores WHERE phase='detect'", db_path)
    return None if df.empty or pd.isna(df.iloc[0, 0]) else str(df.iloc[0, 0])


def kpi_summary(db_path, date):
    scores = _read(
        "SELECT level, score FROM daily_scores WHERE date=? AND phase='detect'",
        db_path, (date,))
    alerts = _read("SELECT level FROM alerts WHERE date=?", db_path, (date,))
    return {
        "scored": int(len(scores)),
        "high": int((scores["level"] == "high").sum()),
        "medium": int((scores["level"] == "medium").sum()),
        "alerts": int(len(alerts)),
        "top_score": round(float(scores["score"].max()), 3) if len(scores) else 0.0,
    }


def score_trend(db_path, days=14, end_date=None):
    """近 N 个检测日内，每天的高危/中危数量，画趋势折线。

    end_date 指定时只统计该日（含）之前的数据：看板回溯历史某一天时，
    趋势图必须跟着回退，否则会出现「标题写 2010-07-09、曲线画 2011-05」的错位。
    """
    sql = ("SELECT date, "
           "SUM(CASE WHEN level='high' THEN 1 ELSE 0 END) AS high_cnt, "
           "SUM(CASE WHEN level='medium' THEN 1 ELSE 0 END) AS medium_cnt "
           "FROM daily_scores WHERE phase='detect'")
    if end_date:
        df = _read(sql + " AND date<=? GROUP BY date ORDER BY date DESC LIMIT ?",
                   db_path, (end_date, days))
    else:
        df = _read(sql + " GROUP BY date ORDER BY date DESC LIMIT ?", db_path, (days,))
    return df.sort_values("date").reset_index(drop=True)


def risk_ranking(db_path, date, limit=15, window_days=1):
    """风险榜：按「近 window_days 日最大综合分」排序，取每人的峰值那天。

    为什么不用当日分：
      单日排序会漏掉「昨天高危、今天回落」的人（真实外带往往是脉冲式的）。
      窗口取最大分并展示峰值日，才能反映近几天谁的风险最高。
    """
    dates = _read(
        "SELECT DISTINCT date FROM daily_scores WHERE phase='detect' AND date<=? "
        "ORDER BY date DESC LIMIT ?", db_path, (date, window_days))
    if dates.empty:
        return pd.DataFrame()
    dl = [str(d) for d in dates["date"].tolist()]
    ph = ",".join("?" * len(dl))
    df = _read(
        f"SELECT s.date, s.user_id, s.score, s.score_if, s.score_lof, s.score_ae, "
        f"s.level, s.top_features, u.true_label "
        f"FROM daily_scores s LEFT JOIN users u ON s.user_id = u.user_id "
        f"WHERE s.phase='detect' AND s.date IN ({ph})", db_path, tuple(dl))
    if df.empty:
        return df

    # 每个用户取窗口内综合分最高的那天
    idx = df.groupby("user_id")["score"].idxmax()
    peak = df.loc[idx].copy()
    # 窗口内高危/中危天数：写进表格，说明这个人是「持续高」还是「脉冲高」
    stat = df.groupby("user_id")["level"].agg(
        high_days=lambda s: int((s == "high").sum()),
        medium_days=lambda s: int((s == "medium").sum()),
    )
    peak = peak.merge(stat, left_on="user_id", right_index=True, how="left")
    peak = peak.sort_values("score", ascending=False).head(limit).reset_index(drop=True)
    return peak.rename(columns={"date": "peak_date"})


def alert_counts(db_path, end_date=None):
    """各级别告警总条数（用于页签计数）。

    不能用「先取 2000 条再数」——告警总数超过这个上限时计数会偏小
    （实测 2895 条时页签显示 1133/867，等于把前 2000 条之外的全丢掉了）。
    """
    q = "SELECT level, COUNT(*) AS n FROM alerts"
    params = ()
    if end_date:
        q += " WHERE date<=?"
        params = (end_date,)
    df = _read(q + " GROUP BY level", db_path, params)
    out = {"high": 0, "medium": 0}
    for r in df.itertuples():
        out[str(r.level)] = int(r.n)
    return out


def alerts_list(db_path, level=None, limit=200, user_id=None, end_date=None):
    q = ("SELECT a.*, u.true_label FROM alerts a "
         "LEFT JOIN users u ON a.user_id = u.user_id WHERE 1=1")
    params = []
    if level in ("high", "medium", "low"):
        q += " AND a.level=?"
        params.append(level)
    if user_id:
        q += " AND a.user_id=?"
        params.append(user_id)
    if end_date:                      # 回溯某段历史时不显示「未来」的告警
        q += " AND a.date<=?"
        params.append(end_date)
    q += " ORDER BY a.date DESC, a.score DESC LIMIT ?"
    params.append(limit)
    return _read(q, db_path, tuple(params))


def alert_detail(db_path, alert_id):
    return _read("SELECT * FROM alerts WHERE id=?", db_path, (alert_id,))


def user_series(db_path, user_id, limit=60, end_date=None):
    """某用户的特征 + 分数时间序列（只看检测期，训练期不参与展示）。

    end_date 指定时只取该日（含）之前的数据：从风险榜点「详情」进来时带上峰值日，
    保证详情页画的就是分析师刚才看到的那段异常，而不是数据文件末尾那段空窗期。
    """
    sql = ("SELECT date, score, score_if, score_lof, score_ae, level, phase "
           "FROM daily_scores WHERE user_id=? AND phase='detect'")
    if end_date:
        scores = _read(sql + " AND date<=? ORDER BY date", db_path, (user_id, end_date))
    else:
        scores = _read(sql + " ORDER BY date", db_path, (user_id,))
    if scores.empty:
        return pd.DataFrame()
    scores = scores.tail(limit)
    start = scores["date"].iloc[0]
    feats = _read(
        "SELECT * FROM daily_features WHERE user_id=? AND date>=? ORDER BY date",
        db_path, (user_id, start))
    if feats.empty:
        return pd.DataFrame()
    df = feats.merge(scores, on="date", how="inner").sort_values("date")
    return df.reset_index(drop=True)


def user_list(db_path, limit=100):
    return _read(
        "SELECT u.user_id, u.true_label, MAX(s.date) AS last_date, "
        "MAX(s.score) AS max_score "
        "FROM users u LEFT JOIN daily_scores s ON u.user_id = s.user_id "
        "WHERE s.phase='detect' GROUP BY u.user_id ORDER BY max_score DESC LIMIT ?",
        db_path, (limit,))


def top_features_json(raw):
    """alerts.features 存的是一行文本；需要结构化时另存一份 JSON 到内存即可。"""
    try:
        return json.loads(raw)
    except Exception:
        return None