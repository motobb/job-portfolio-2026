# 内部威胁检测 · CERT 数据集使用方案

> 选题：基于异常检测算法的内部威胁检测与预警设计与实现
> 用途：把第一步的「模拟数据」替换成公开真实数据集的落地指南
> 数据来源：CERT Insider Threat Test Dataset（卡内基梅隆大学 SEI）

---

## 一、为什么用 CERT 数据集

- 学术界**最主流**的内部威胁公开数据集，绝大多数相关论文都拿它做实验，好写文献、好对比；
- 有**真实标注**（哪个用户是内鬼、哪些活动是恶意的），能算准确率/召回率/F1/AUC；
- 完全模拟真实企业 IT 行为，字段齐全，适合你的「用户行为日志」思路。

## 二、数据集基本信息

| 项目 | 说明 |
|---|---|
| 全称 | CERT Insider Threat Test Dataset（r6.2 为最新常用版） |
| 规模 | 约 4000 名员工（一说 2500）、1.35 亿条活动记录 |
| 内鬼 | 仅 **5 人**，恶意活动仅 **470 条** |
| ⚠️ 关键难点 | **极度不平衡**：5 个异常 vs 4000 个正常，直接用「准确率」会失真，必须看召回率/F1/AUC |

## 三、核心文件构成（哪些文件、有什么字段）

| 文件 | 内容 | 关键字段 |
|---|---|---|
| `logon.csv` | 登录/登出 | ID、date、user、PC、activity |
| `device.csv` | U盘插拔 | ID、date、user、PC、activity（connect/disconnect） |
| `file.csv` | 文件操作 | ID、date、user、PC、filename、content |
| `email.csv` | 邮件往来 | ID、date、user、to/cc/bcc、size、attachments |
| `http.csv` | 网页浏览 | ID、date、user、PC、URL（**体积最大**，几百 GB） |
| `psychometric.csv` | 大五人格 | user、开放性/尽责/外向/宜人/神经质 |
| `LDAP/` | 人事信息 | 岗位、部门、主管关系等 |
| `answers/` | 内鬼标注 | insiders.csv（内鬼名单）、场景说明 |

## 四、推荐下载方式（别下官方 100GB）

1. **首选 HuggingFace 镜像**（推荐，可只下需要的文件）：
   - 仓库：`nguynn/cert-insider-threat-datasets`
   - 用 `snapshot_download` 配合 `allow_patterns` 只下 `logon.csv / device.csv / file.csv / email.csv / psychometric.csv / answers/`，**跳过 http.csv**（它是体积大头）。
2. **Kaggle 镜像**（备选）：
   - `mrajaxnp/cert-insider-threat-detection-research`，同样只下几个活动日志 csv。
3. 官方（不建议，100GB）：`resources.sei.cmu.edu` / `kilthub.cmu.edu`（DOI: 10.1184/R1/12841247）。

## 五、数据准备的关键提醒

1. **日期格式**：CERT 的 date 是 `MM/DD/YYYY HH:MM:SS`，读入后要用 `pd.to_datetime` 统一，再提取「时段、星期、是否工作时间」做时间特征（F7–F10）。
2. **内鬼标注在 `answers/`**：做算法评估时，用 `insiders.csv` 把用户打上「正常/异常」标签，才能算召回率/F1/AUC。
3. **不要一上来读全量**：先用某个单文件（如 `logon.csv`）小批量验证流程，再扩到多文件融合。
4. **http.csv 可以不做**：它不是本课题必需，且体积巨大，跳过可省大量时间。

## 六、落到本项目的衔接

- 第一步代码 `step1_feature_detection.py` 里的 `generate_simulated_logs()` 是占位；
- 第三步代码 `step3_cert_loader.py` 提供了读 CERT 各 csv 的骨架函数，替换掉模拟数据即可；
- 特征清单里的 F1–F14 都能从 `logon/device/file/email` 四个文件算出，`psychometric.csv` 可作为额外特征（进阶）。
