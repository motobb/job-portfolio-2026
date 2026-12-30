-- ============================================================
-- 03 MySQL 8.0 写法对照（面试投 MySQL 岗时看这份）
-- 本项目本地用 SQLite 免安装跑通；与 MySQL 8.0 的差异只有几处：
--   1. 自增主键：SQLite INTEGER PRIMARY KEY AUTOINCREMENT → MySQL INT AUTO_INCREMENT PRIMARY KEY
--   2. 字符串日期取年月：SQLite substr(date_id,1,7) → MySQL DATE_FORMAT(full_date,'%Y-%m')
--   3. 空值替换：SQLite IFNULL 两者都支持，MySQL 还支持 IF()
--   4. 标识符引号：SQLite/MySQL 都支持反引号 `字段名`
--   5. CTE / 窗口函数 / ROW_NUMBER / RANK / LAG：MySQL 8.0 与 SQLite 3.25+ 均支持
-- ============================================================

-- MySQL 建表节选
/*
CREATE TABLE fact_sales (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    date_id      DATE        NOT NULL,
    region_id    INT         NOT NULL,
    product_id   INT         NOT NULL,
    channel_id   INT         NOT NULL,
    qty          DECIMAL(10,2) NOT NULL,
    unit_price   DECIMAL(10,2) NOT NULL,
    sales_amount DECIMAL(12,2) NOT NULL,
    KEY idx_fact_date (date_id),
    KEY idx_fact_region (region_id),
    KEY idx_fact_product (product_id),
    CONSTRAINT fk_date    FOREIGN KEY (date_id)    REFERENCES dim_date(date_id),
    CONSTRAINT fk_region  FOREIGN KEY (region_id)  REFERENCES dim_region(region_id),
    CONSTRAINT fk_product FOREIGN KEY (product_id) REFERENCES dim_product(product_id),
    CONSTRAINT fk_channel FOREIGN KEY (channel_id) REFERENCES dim_channel(channel_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
*/

-- Q04 的 MySQL 写法（DATE_FORMAT 取月份，其余一致）
/*
WITH m AS (
    SELECT DATE_FORMAT(full_date, '%Y-%m') AS 月份,
           ROUND(SUM(f.sales_amount), 2) AS 销售额
    FROM fact_sales f
    JOIN dim_date d ON f.date_id = d.date_id
    GROUP BY DATE_FORMAT(full_date, '%Y-%m')
)
SELECT 月份,
       销售额,
       LAG(销售额) OVER (ORDER BY 月份) AS 上月销售额,
       ROUND(100.0 * (销售额 - LAG(销售额) OVER (ORDER BY 月份))
             / NULLIF(LAG(销售额) OVER (ORDER BY 月份), 0), 2) AS 环比增长率
FROM m
ORDER BY 月份;
*/

-- Q02 的 MySQL 写法（窗口函数计算总销售额占比，语法完全相同）
/*
SELECT r.region_name AS 区域,
       ROUND(SUM(f.qty), 0) AS 总销量,
       ROUND(SUM(f.sales_amount), 2) AS 销售额,
       ROUND(100.0 * SUM(f.sales_amount) / SUM(SUM(f.sales_amount)) OVER (), 2) AS 销售额占比
FROM fact_sales f
JOIN dim_region r ON f.region_id = r.region_id
GROUP BY r.region_name
ORDER BY 销售额 DESC;
*/
