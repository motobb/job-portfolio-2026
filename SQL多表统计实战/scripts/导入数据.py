# -*- coding: utf-8 -*-
"""
把原始销售 Excel 清洗后导入 SQLite 数据库（5 张表：4 维度 + 1 事实）。
清洗口径与《AI Agent 自动化周报工具》保持一致，保证两个项目数字可互相印证。
"""
import os
import sqlite3
import pandas as pd

BASE = r"E:\工作项目\SQL多表统计实战"
SRC = os.path.join(BASE, "data", "原始销售数据.xlsx")
DB = os.path.join(BASE, "output", "sales.db")
SCHEMA = os.path.join(BASE, "sql", "01_建表.sql")
WEEK = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def clean():
    df = pd.read_excel(SRC)
    raw_rows = len(df)
    raw_nulls = int(df.isna().sum().sum())

    # 日期统一为 YYYY-MM-DD
    df["日期"] = df["日期"].astype(str).str.split(" ").str[0]
    df["日期"] = pd.to_datetime(df["日期"])

    # 区域名规范：广东 → 华南
    df["区域"] = df["区域"].replace({"广东": "华南"})

    # 销量空值按「产品 + 区域」分组均值补齐，再重算销售额
    df["销量"] = df.groupby(["产品", "区域"])["销量"].transform(lambda x: x.fillna(x.mean()))
    df["销售额"] = df["销量"] * df["单价"]
    return df, raw_rows, raw_nulls


def main():
    df, raw_rows, raw_nulls = clean()
    if os.path.exists(DB):
        os.remove(DB)
    conn = sqlite3.connect(DB)
    conn.execute("PRAGMA foreign_keys = ON")
    with open(SCHEMA, "r", encoding="utf-8") as f:
        conn.executescript(f.read())

    products = sorted(df["产品"].dropna().unique().tolist())
    regions = sorted(df["区域"].dropna().unique().tolist())
    channels = sorted(df["销售渠道"].dropna().unique().tolist())
    dates = sorted(df["日期"].dropna().unique().tolist())

    conn.executemany("INSERT INTO dim_product VALUES (?, ?)",
                     [(i + 1, p) for i, p in enumerate(products)])
    conn.executemany("INSERT INTO dim_region VALUES (?, ?)",
                     [(i + 1, r) for i, r in enumerate(regions)])
    conn.executemany("INSERT INTO dim_channel VALUES (?, ?)",
                     [(i + 1, c) for i, c in enumerate(channels)])
    conn.executemany("INSERT INTO dim_date VALUES (?, ?, ?, ?, ?, ?)", [
        (d.strftime("%Y-%m-%d"), d.strftime("%Y-%m-%d"), d.year, d.month,
         (d.month - 1) // 3 + 1, WEEK[d.weekday()])
        for d in dates
    ])

    pid = {p: i + 1 for i, p in enumerate(products)}
    rid = {r: i + 1 for i, r in enumerate(regions)}
    cid = {c: i + 1 for i, c in enumerate(channels)}

    rows = []
    for _, r in df.iterrows():
        rows.append((
            r["日期"].strftime("%Y-%m-%d"),
            rid[r["区域"]],
            pid[r["产品"]],
            cid[r["销售渠道"]],
            round(float(r["销量"]), 2),
            round(float(r["单价"]), 2),
            round(float(r["销售额"]), 2),
        ))
    conn.executemany(
        "INSERT INTO fact_sales (date_id, region_id, product_id, channel_id, qty, unit_price, sales_amount) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)", rows
    )
    conn.commit()

    print("DB:", DB)
    print("原始行数:", raw_rows, "原始空值:", raw_nulls, "导入事实行:", len(rows))
    print("维度: 产品", len(products), "/ 区域", len(regions), "/ 渠道", len(channels), "/ 日期", len(dates))
    print("总销售额:", round(df["销售额"].sum(), 2), "总销量:", round(df["销量"].sum(), 2))
    conn.close()


if __name__ == "__main__":
    main()
