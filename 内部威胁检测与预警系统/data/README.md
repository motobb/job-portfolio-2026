# data 目录说明

本目录只保留公开标注文件 `answers/insiders.csv`（70 条内鬼标注，来自 CERT 公开数据集）。

以下文件体积较大或含个人/论文信息，**不随 GitHub 项目集公开**，本地运行后会自动生成或需自行下载：

| 文件/目录 | 体积 | 说明 | 获取方式 |
|---|---|---|---|
| `cert_r4.2/*` | 约 1.6 GB | CERT r4.2 原始日志（logon / device / file / email / psychometric / LDAP） | CMU SEI 官方发布，DOI: `10.1184/R1/12841247.v1`；镜像仓库 `jinmang2/cert_insider_threat` |
| `insider.db` | 约 89 MB | SQLite 运行结果库 | `python run_daily.py` 自动生成 |
| `logs.csv` | 约 75 MB | 统一格式行为日志 | `python run_daily.py` 自动生成 |
| `model_bundle.joblib` | 约 46 MB | 三模型与 ECDF 阈值包 | `python run_daily.py` 自动生成 |
| `*.log` | 几十 KB | 流水线运行日志 | 运行时生成 |

## 无数据集也能跑

把 `config.py` 中 `DATA_SOURCE = "cert"` 改为 `"simulate"`，执行：

```bash
python run_daily.py
python app.py
```

即可用内置模拟日志（60 人 / 60 天 / 3 个内鬼，含赶工期误报干扰）跑通全部五个模块与看板。
