# 深圳 AI 具身智能产业分析

行业研究型数据分析项目：围绕深圳 AI / 具身智能产业，整理企业图谱与公开产业指标，做产业链拆解与数据可视化，输出可交互 HTML 报告和 Jupyter Notebook。

## 目录结构

```
深圳 AI 具身智能产业分析/
├── data/
│   ├── 深圳具身智能企业图谱.csv     # 14 家深圳头部企业
│   └── 深圳具身智能产业指标.csv     # 16 项公开产业指标
├── scripts/
│   ├── 产业分析.py                  # 清洗、统计与出图
│   └── 生成notebook.py              # 生成 Jupyter Notebook 版
└── output/
    ├── 深圳AI具身智能产业分析.ipynb  # 可在 Jupyter 直接运行
    ├── 深圳AI具身智能产业分析报告.html
    └── 深圳具身智能产业图谱.png
```

## 关键结论

- 产业链分布：整机 7 家、具身大脑 3 家、核心零部件 3 家、工业 AI 1 家。
- 覆盖公开指标：2426 亿元产值、167 起融资、262.7% AI 岗位增幅等。
- 数据处理：文本数值（「约 200」「超 100」）用正则提取数字后再排序比较；按细分领域首段拆分产业链环节。

## 怎么运行

```bash
python scripts/产业分析.py
python scripts/生成notebook.py
# 或在 Jupyter 中打开 output/深圳AI具身智能产业分析.ipynb，Kernel → Restart & Run All
```
