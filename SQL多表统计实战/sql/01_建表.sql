-- ============================================================
-- 01 建表语句（SQLite 语法，MySQL 8.0 仅需注意 AUTOINCREMENT / 日期函数差异）
-- 5 张表：4 张维度表 + 1 张事实表，星型模型
-- 数据来源：AI Agent 自动化周报工具的 168 行真实销售数据（清洗后导入）
-- ============================================================

PRAGMA foreign_keys = ON;

-- 产品维度表
CREATE TABLE IF NOT EXISTS dim_product (
    product_id   INTEGER PRIMARY KEY,
    product_name TEXT NOT NULL UNIQUE
);

-- 区域维度表（已将「广东」规范为「华南」）
CREATE TABLE IF NOT EXISTS dim_region (
    region_id   INTEGER PRIMARY KEY,
    region_name TEXT NOT NULL UNIQUE
);

-- 销售渠道维度表
CREATE TABLE IF NOT EXISTS dim_channel (
    channel_id   INTEGER PRIMARY KEY,
    channel_name TEXT NOT NULL UNIQUE
);

-- 日期维度表
CREATE TABLE IF NOT EXISTS dim_date (
    date_id   TEXT PRIMARY KEY,          -- YYYY-MM-DD
    full_date TEXT NOT NULL,
    year      INTEGER NOT NULL,
    month     INTEGER NOT NULL,
    quarter   INTEGER NOT NULL,
    weekday   TEXT NOT NULL
);

-- 销售事实表
CREATE TABLE IF NOT EXISTS fact_sales (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    date_id      TEXT    NOT NULL,
    region_id    INTEGER NOT NULL,
    product_id   INTEGER NOT NULL,
    channel_id   INTEGER NOT NULL,
    qty          REAL    NOT NULL,
    unit_price   REAL    NOT NULL,
    sales_amount REAL    NOT NULL,
    FOREIGN KEY (date_id)    REFERENCES dim_date(date_id),
    FOREIGN KEY (region_id)  REFERENCES dim_region(region_id),
    FOREIGN KEY (product_id) REFERENCES dim_product(product_id),
    FOREIGN KEY (channel_id) REFERENCES dim_channel(channel_id)
);

CREATE INDEX IF NOT EXISTS idx_fact_date    ON fact_sales(date_id);
CREATE INDEX IF NOT EXISTS idx_fact_region  ON fact_sales(region_id);
CREATE INDEX IF NOT EXISTS idx_fact_product ON fact_sales(product_id);
