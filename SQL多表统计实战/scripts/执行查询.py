# -*- coding: utf-8 -*-
"""逐题执行 02_统计查询.sql，导出 Markdown 与 Excel 结果。"""
import os
import re
import sqlite3
import pandas as pd

BASE = r"E:\工作项目\SQL多表统计实战"
DB = os.path.join(BASE, "output", "sales.db")
SQL = os.path.join(BASE, "sql", "02_统计查询.sql")
OUT_MD = os.path.join(BASE, "output", "查询结果.md")
OUT_XLSX = os.path.join(BASE, "output", "查询结果.xlsx")


def parse_queries(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    parts = re.split(r"(?=^-- @Q\d{2} )", text, flags=re.M)
    queries = []
    for p in parts:
        m = re.match(r"^-- @(Q\d{2}) (.+?)\n(.*)", p, re.S)
        if m:
            code, title, body = m.group(1), m.group(2).strip(), m.group(3)
            # 去掉正文里以 -- 开头的注释行
            body = "\n".join(line for line in body.splitlines() if not line.strip().startswith("--"))
            queries.append((code, title, body.strip()))
    return queries


def to_md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(str(c) for c in cols) + " |",
             "| " + " | ".join("---" for _ in cols) + " |"]
    for _, row in df.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |")
    return "\n".join(lines)


def main():
    conn = sqlite3.connect(DB)
    queries = parse_queries(SQL)
    md = ["# SQL 多表统计 · 12 题执行结果\n",
          "数据库：`output/sales.db`（168 行事实数据，5 张关联表）。\n",
          "执行方式：`python scripts/导入数据.py && python scripts/执行查询.py`\n"]
    with pd.ExcelWriter(OUT_XLSX, engine="openpyxl") as writer:
        for code, title, q in queries:
            df = pd.read_sql_query(q, conn)
            md.append(f"## {code} {title}\n")
            md.append("```sql\n" + q + "\n```\n")
            md.append(to_md_table(df) + "\n")
            sheet = f"{code}_{title}"[:31].replace("/", "_")
            df.to_excel(writer, sheet_name=sheet, index=False)
            print(f"{code} {title}: {len(df)} 行")
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    print("导出:", OUT_MD, OUT_XLSX)
    conn.close()


if __name__ == "__main__":
    main()
