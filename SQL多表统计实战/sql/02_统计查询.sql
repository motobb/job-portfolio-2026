-- ============================================================
-- 02 统计查询 12 题（每题以 -- @QNN 标题 开头，执行脚本按此切分）
-- 覆盖：多表 JOIN、GROUP BY、HAVING、CTE、窗口函数、CASE WHEN、子查询
-- ============================================================

-- @Q01 三表以上关联：最近 10 条销售明细
SELECT d.full_date AS 日期,
       r.region_name AS 区域,
       p.product_name AS 产品,
       c.channel_name AS 渠道,
       f.qty AS 销量,
       f.unit_price AS 单价,
       f.sales_amount AS 销售额
FROM fact_sales f
JOIN dim_date d    ON f.date_id = d.date_id
JOIN dim_region r  ON f.region_id = r.region_id
JOIN dim_product p ON f.product_id = p.product_id
JOIN dim_channel c ON f.channel_id = c.channel_id
ORDER BY d.full_date DESC, f.sales_amount DESC
LIMIT 10;

-- @Q02 按区域汇总销量与销售额，并计算销售额占比（窗口函数）
SELECT r.region_name AS 区域,
       ROUND(SUM(f.qty), 0) AS 总销量,
       ROUND(SUM(f.sales_amount), 2) AS 销售额,
       ROUND(100.0 * SUM(f.sales_amount) / SUM(SUM(f.sales_amount)) OVER (), 2) AS 销售额占比
FROM fact_sales f
JOIN dim_region r ON f.region_id = r.region_id
GROUP BY r.region_name
ORDER BY 销售额 DESC;

-- @Q03 按产品汇总销售额，用 HAVING 筛出高于整体平均值的产品
SELECT p.product_name AS 产品,
       ROUND(SUM(f.sales_amount), 2) AS 销售额,
       ROUND(SUM(f.qty), 0) AS 总销量
FROM fact_sales f
JOIN dim_product p ON f.product_id = p.product_id
GROUP BY p.product_name
HAVING SUM(f.sales_amount) > (
    SELECT AVG(产品销售额) FROM (
        SELECT SUM(sales_amount) AS 产品销售额
        FROM fact_sales GROUP BY product_id
    )
)
ORDER BY 销售额 DESC;

-- @Q04 按月份统计销售额与环比增长率（CTE + LAG 窗口函数）
WITH m AS (
    SELECT substr(f.date_id, 1, 7) AS 月份,
           ROUND(SUM(f.sales_amount), 2) AS 销售额
    FROM fact_sales f
    GROUP BY substr(f.date_id, 1, 7)
)
SELECT 月份,
       销售额,
       LAG(销售额) OVER (ORDER BY 月份) AS 上月销售额,
       ROUND(100.0 * (销售额 - LAG(销售额) OVER (ORDER BY 月份))
             / NULLIF(LAG(销售额) OVER (ORDER BY 月份), 0), 2) AS 环比增长率
FROM m
ORDER BY 月份;

-- @Q05 每个区域销售额第一的产品（ROW_NUMBER 分区排名）
WITH rank_region AS (
    SELECT r.region_name AS 区域,
           p.product_name AS 产品,
           ROUND(SUM(f.sales_amount), 2) AS 销售额,
           ROW_NUMBER() OVER (PARTITION BY r.region_name ORDER BY SUM(f.sales_amount) DESC) AS rn
    FROM fact_sales f
    JOIN dim_region r  ON f.region_id = r.region_id
    JOIN dim_product p ON f.product_id = p.product_id
    GROUP BY r.region_name, p.product_name
)
SELECT 区域, 产品, 销售额
FROM rank_region
WHERE rn = 1
ORDER BY 销售额 DESC;

-- @Q06 区域 × 渠道交叉统计（GROUP BY 两维 + CASE WHEN 行转列）
SELECT r.region_name AS 区域,
       ROUND(SUM(CASE WHEN c.channel_name = '线上' THEN f.sales_amount ELSE 0 END), 2) AS 线上销售额,
       ROUND(SUM(CASE WHEN c.channel_name = '线下' THEN f.sales_amount ELSE 0 END), 2) AS 线下销售额,
       ROUND(SUM(CASE WHEN c.channel_name = '直播' THEN f.sales_amount ELSE 0 END), 2) AS 直播销售额,
       ROUND(SUM(f.sales_amount), 2) AS 合计
FROM fact_sales f
JOIN dim_region r  ON f.region_id = r.region_id
JOIN dim_channel c ON f.channel_id = c.channel_id
GROUP BY r.region_name
ORDER BY 合计 DESC;

-- @Q07 各产品价格带分布（CASE WHEN 分组）
SELECT p.product_name AS 产品,
       MIN(f.unit_price) AS 最低单价,
       MAX(f.unit_price) AS 最高单价,
       ROUND(AVG(f.unit_price), 2) AS 平均单价,
       CASE WHEN AVG(f.unit_price) >= 600 THEN '高价位'
            WHEN AVG(f.unit_price) >= 300 THEN '中价位'
            ELSE '低价位' END AS 价格带
FROM fact_sales f
JOIN dim_product p ON f.product_id = p.product_id
GROUP BY p.product_name
ORDER BY 平均单价 DESC;

-- @Q08 各渠道销量、销售额与平均单价（总销售额 ÷ 总销量）
SELECT c.channel_name AS 渠道,
       ROUND(SUM(f.qty), 0) AS 总销量,
       ROUND(SUM(f.sales_amount), 2) AS 销售额,
       ROUND(SUM(f.sales_amount) / SUM(f.qty), 2) AS 平均单价,
       COUNT(*) AS 记录数
FROM fact_sales f
JOIN dim_channel c ON f.channel_id = c.channel_id
GROUP BY c.channel_name
ORDER BY 销售额 DESC;

-- @Q09 销售额低于本区域平均值的记录数（CTE + 关联比较）
WITH region_avg AS (
    SELECT region_id, AVG(sales_amount) AS 区域均额
    FROM fact_sales GROUP BY region_id
)
SELECT r.region_name AS 区域,
       COUNT(*) AS 总记录数,
       SUM(CASE WHEN f.sales_amount < ra.区域均额 THEN 1 ELSE 0 END) AS 低于均额记录数,
       ROUND(100.0 * SUM(CASE WHEN f.sales_amount < ra.区域均额 THEN 1 ELSE 0 END) / COUNT(*), 2) AS 占比
FROM fact_sales f
JOIN dim_region r ON f.region_id = r.region_id
JOIN region_avg ra ON f.region_id = ra.region_id
GROUP BY r.region_name
ORDER BY 占比 DESC;

-- @Q10 按季度与区域汇总，HAVING 过滤季度销售额超过 10 万的组合
SELECT d.quarter AS 季度,
       r.region_name AS 区域,
       ROUND(SUM(f.sales_amount), 2) AS 销售额,
       ROUND(SUM(f.qty), 0) AS 总销量
FROM fact_sales f
JOIN dim_date d   ON f.date_id = d.date_id
JOIN dim_region r ON f.region_id = r.region_id
GROUP BY d.quarter, r.region_name
HAVING SUM(f.sales_amount) > 100000
ORDER BY d.quarter, 销售额 DESC;

-- @Q11 产品销售额排名与累计占比（RANK + SUM OVER，帕累托分析）
WITH p AS (
    SELECT product_name, SUM(sales_amount) AS 销售额
    FROM fact_sales f JOIN dim_product p USING (product_id)
    GROUP BY product_name
)
SELECT product_name AS 产品,
       ROUND(销售额, 2) AS 销售额,
       RANK() OVER (ORDER BY 销售额 DESC) AS 排名,
       ROUND(100.0 * SUM(销售额) OVER (ORDER BY 销售额 DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
             / SUM(销售额) OVER (), 2) AS 累计占比
FROM p
ORDER BY 排名;

-- @Q12 数据质量核对：行数与外键孤儿检查
SELECT 'fact_sales 事实表行数' AS 检查项, COUNT(*) AS 数值 FROM fact_sales
UNION ALL SELECT 'dim_product 产品数', COUNT(*) FROM dim_product
UNION ALL SELECT 'dim_region 区域数', COUNT(*) FROM dim_region
UNION ALL SELECT 'dim_channel 渠道数', COUNT(*) FROM dim_channel
UNION ALL SELECT 'dim_date 日期数', COUNT(*) FROM dim_date
UNION ALL SELECT '孤儿记录（日期）', COUNT(*) FROM fact_sales f LEFT JOIN dim_date d ON f.date_id = d.date_id WHERE d.date_id IS NULL
UNION ALL SELECT '孤儿记录（区域）', COUNT(*) FROM fact_sales f LEFT JOIN dim_region r ON f.region_id = r.region_id WHERE r.region_id IS NULL
UNION ALL SELECT '孤儿记录（产品）', COUNT(*) FROM fact_sales f LEFT JOIN dim_product p ON f.product_id = p.product_id WHERE p.product_id IS NULL
UNION ALL SELECT '孤儿记录（渠道）', COUNT(*) FROM fact_sales f LEFT JOIN dim_channel c ON f.channel_id = c.channel_id WHERE c.channel_id IS NULL;
