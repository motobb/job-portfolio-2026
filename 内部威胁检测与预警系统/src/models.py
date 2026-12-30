# -*- coding: utf-8 -*-
"""三个无监督检测模型 + 统一的分数归一化 + 模型包的保存/加载。

三个模型（与开题 PPT「算法选择与理由」一致）：
  1. 孤立森林 Isolation Forest —— 全局离群点，随机切分隔离
  2. LOF 局部离群因子          —— 局部密度偏离，看邻居
  3. 自编码器 AutoEncoder      —— 学「正常行为」的压缩-还原，看重建误差

统一接口：
  fit(X)         用历史正常数据拟合
  raw_score(X)   输出原始异常分（越大越异常，三种模型尺度不同）
经过 ECDFNormalizer 映射到 0-1 之后，三个分数才可比较、才能求综合分、
才能按分位数定级。这一步是「三算法可比」的关键，也是论文里要写清楚的地方。

注意：自编码器这里用 sklearn 的 MLPRegressor 做「输入=输出」的浅层实现，
避免引入 PyTorch 依赖；论文中如实写「浅层神经网络模拟自编码器」。
"""

from __future__ import annotations

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

try:                                   # 读取 LOF 抽样上限等配置
    import config
except ImportError:                    # 单独运行本模块时给默认值
    config = None

from src.features import FEATURE_COLUMNS

MODEL_KEYS = ["iforest", "lof", "autoencoder"]
MODEL_CN = {"iforest": "孤立森林", "lof": "LOF", "autoencoder": "自编码器"}
SCORE_COLUMNS = {"iforest": "score_if", "lof": "score_lof", "autoencoder": "score_ae"}


# ============================================================
# 1. 三个模型
# ============================================================
class IsolationForestDetector:
    name = "iforest"

    def __init__(self, contamination=0.05, random_state=42):
        self.model = IsolationForest(
            n_estimators=100, contamination=contamination, random_state=random_state
        )

    def fit(self, X):
        self.model.fit(X)
        return self

    def raw_score(self, X):
        return -self.model.score_samples(X)      # 越大越异常


class LOFDetector:
    name = "lof"

    def __init__(self, contamination=0.05, n_neighbors=20):
        # novelty=True 才能在训练完成后给新数据打分（系统每天都要打新数据）
        self.model = LocalOutlierFactor(
            n_neighbors=n_neighbors, contamination=contamination, novelty=True
        )

    def fit(self, X):
        self.model.fit(X)
        return self

    def raw_score(self, X):
        return -self.model.score_samples(X)


class AutoencoderDetector:
    name = "autoencoder"

    def __init__(self, random_state=42):
        self.model = MLPRegressor(
            hidden_layer_sizes=(16, 8, 16),     # 压缩到 8 维瓶颈再还原
            activation="relu",
            solver="adam",
            learning_rate_init=0.001,
            max_iter=2000,
            early_stopping=True,
            n_iter_no_change=50,
            validation_fraction=0.1,
            random_state=random_state,
        )

    def fit(self, X):
        self.model.fit(X, X)
        return self

    def raw_score(self, X):
        recon = self.model.predict(X)
        return ((X - recon) ** 2).mean(axis=1)   # 重建误差越大越异常


def make_detectors(contamination=0.05, seed=42):
    return {
        "iforest": IsolationForestDetector(contamination, random_state=seed),
        "lof": LOFDetector(contamination),
        "autoencoder": AutoencoderDetector(random_state=seed),
    }


# ============================================================
# 2. 分数归一化：用训练期分数的经验分布(ECDF)把任意分映射到 0-1
#    含义：这个分数高于历史上百分之多少的正常记录 → 直接可读、可跨模型比较
# ============================================================
class ECDFNormalizer:
    def __init__(self, ref_scores: np.ndarray):
        self.ref = np.sort(np.asarray(ref_scores, dtype=float))

    def transform(self, scores: np.ndarray) -> np.ndarray:
        scores = np.asarray(scores, dtype=float)
        pos = np.searchsorted(self.ref, scores, side="right")
        return pos / max(len(self.ref), 1)


# ============================================================
# 3. 模型包：一次训练，反复使用（Flask 启动时加载）
# ============================================================
class ModelBundle:
    def __init__(self, detectors, normalizers, scaler, baseline_mean, baseline_std,
                 global_mean, global_std, meta=None):
        self.detectors = detectors
        self.normalizers = normalizers
        self.scaler = scaler
        self.baseline_mean = baseline_mean      # index=user_id, 列=14 项特征
        self.baseline_std = baseline_std
        self.global_mean = global_mean          # 全局均值（新用户兜底）
        self.global_std = global_std
        self.meta = meta or {}

    # --- 打分 ---
    def score_frame(self, feats: pd.DataFrame) -> pd.DataFrame:
        """输入 MultiIndex(user_id, date) 的 14 维特征表，输出含三模型分和综合分的表。"""
        X = self.scaler.transform(feats[FEATURE_COLUMNS].values)
        out = pd.DataFrame(index=feats.index)
        normalized = {}
        for key in MODEL_KEYS:
            raw = self.detectors[key].raw_score(X)
            norm = self.normalizers[key].transform(raw)
            normalized[key] = norm
            out[SCORE_COLUMNS[key]] = norm
        out["score"] = np.mean([normalized[k] for k in MODEL_KEYS], axis=0)
        return out

    def score_vector(self, values: dict) -> dict:
        """手动录入用：给一条 14 维特征（dict），返回三模型分和综合分。"""
        row = np.array([[float(values.get(c, 0) or 0) for c in FEATURE_COLUMNS]])
        X = self.scaler.transform(row)
        res = {}
        for key in MODEL_KEYS:
            res[SCORE_COLUMNS[key]] = float(self.normalizers[key].transform(
                self.detectors[key].raw_score(X))[0])
        res["score"] = float(np.mean([res[SCORE_COLUMNS[k]] for k in MODEL_KEYS]))
        return res

    # --- 个人基线（用于命中特征解释）---
    def user_baseline(self, user_id):
        if user_id in self.baseline_mean.index:
            return (self.baseline_mean.loc[user_id],
                    self.baseline_std.loc[user_id],
                    "个人基线")
        return self.global_mean, self.global_std, "全局基线（该用户无历史）"

    # --- 持久化 ---
    def save(self, path):
        joblib.dump(self, path)

    @staticmethod
    def load(path):
        return joblib.load(path)


def train_bundle(train_feats: pd.DataFrame, contamination=0.05,
                 seed: int = 42) -> ModelBundle:
    """用训练期（历史正常期）特征训练三个模型、拟合归一化器和个人基线。

    seed 控制孤立森林与自编码器的随机性（LOF 本身确定性），
    稳定性实验靠换种子重复跑得到「均值 ± 标准差」。
    """
    scaler = StandardScaler()
    X = scaler.fit_transform(train_feats[FEATURE_COLUMNS].values)

    cap = int(getattr(config, "LOF_FIT_SAMPLES", 0) or 0)
    rng = np.random.RandomState(seed)

    detectors, normalizers = {}, {}
    for key, det in make_detectors(contamination, seed=seed).items():
        if key == "lof" and cap and len(X) > cap:
            # LOF 需要 k 近邻查询，全量训练太慢；按固定种子抽样，保证可复现
            idx = rng.choice(len(X), cap, replace=False)
            X_fit = X[idx]
        else:
            X_fit = X
        det.fit(X_fit)
        detectors[key] = det
        normalizers[key] = ECDFNormalizer(det.raw_score(X_fit))
        if key == "lof" and len(X_fit) < len(X):
            print(f"    LOF 训练抽样：{len(X_fit):,} / {len(X):,} 条"
                  f"（config.LOF_FIT_SAMPLES={cap}）")

    baseline_mean = train_feats.groupby(level="user_id")[FEATURE_COLUMNS].mean()
    baseline_std = train_feats.groupby(level="user_id")[FEATURE_COLUMNS].std().fillna(0.0)
    global_mean = train_feats[FEATURE_COLUMNS].mean()
    # 全局 std 兜底：避免某些特征在全局上恒为 0 导致除零
    global_std = train_feats[FEATURE_COLUMNS].std().replace(0, np.nan).fillna(1.0)

    meta = {
        "n_train_rows": int(len(train_feats)),
        "n_users": int(train_feats.index.get_level_values("user_id").nunique()),
        "date_start": str(train_feats.index.get_level_values("date").min().date()),
        "date_end": str(train_feats.index.get_level_values("date").max().date()),
    }
    return ModelBundle(detectors, normalizers, scaler, baseline_mean, baseline_std,
                       global_mean, global_std, meta)