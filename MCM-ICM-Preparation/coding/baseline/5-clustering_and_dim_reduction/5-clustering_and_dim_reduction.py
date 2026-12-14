"""
MCM/ICM Baseline Series: 05 - Clustering & Dimension Reduction (纯数据处理与建模产出)

核心职责（已剥离绘图、LaTeX 与通用评估，独立单文件设计）：
1. 接收无监督特征数据（支持训练集及可选的验证集/测试集，内置 CSV 路径或 DataFrame 加载）；
2. 执行输入数据审查（阻断缺失/无穷/非数值/ID泄露；对常量列、强偏态、IQR 离群点与量纲差异提示调用 coding/preprocessing/）；
3. 支持单次选择一种无监督模型：
   - 'kmeans':       欧氏 K-Means 聚类（支持指定 K 或按轮廓系数在 k_range 内自动寻优）
   - 'hierarchical': 凝聚层次聚类（Ward 等链接准则，并支持基于训练集簇质心映射 val/test 样本）
   - 'pca':          主成分分析降维（支持整数维度或累计方差解释阈值，输出主成分得分与重构误差）
4. 产出主结果表（cluster_assignments.csv 或 pca_scores.csv）、内生分析表（k_selection/cluster_profiles/loadings 等）与双总账。
"""

import json
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.preprocessing import StandardScaler


class MCMUnsupervisedBaseline:
    """
    无监督聚类与降维基准流水线（单模型选择 + 簇分配/主成分得分与内生分析产物导出）
    """

    MODEL_FAMILIES = {"kmeans", "hierarchical", "pca"}

    def __init__(
        self,
        train_data: Union[str, Path, pd.DataFrame],
        val_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        test_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        feature_cols: Optional[List[str]] = None,
        id_col: Optional[str] = None,
        exclude_cols: Optional[List[str]] = None,
        model_type: str = "kmeans",               # 'kmeans', 'hierarchical', 'pca'
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        standardize: bool = True,                 # 量纲差异大时聚类与 PCA 均强烈建议开启（仅在 train fit）
        # --- 聚类超参数 ---
        n_clusters: Optional[int] = None,         # None 时在 k_range 内按轮廓系数自动寻优
        k_range: Tuple[int, int] = (2, 8),
        evaluate_k_range: bool = True,            # 即使指定了 n_clusters 也记录 k_range 对比表
        linkage: str = "ward",                    # hierarchical 链接方式: 'ward', 'complete', 'average', 'single'
        # --- PCA 超参数 ---
        n_components: Optional[Union[int, float]] = 0.85,  # int 为保留维度；float (0,1) 为累计方差阈值
        drop_constant_features: bool = True,
        random_state: int = 42,
    ):
        """
        初始化无监督聚类与降维基准模型。
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")

        self.model_type = model_clean
        self.id_col = id_col
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.standardize = standardize
        self.n_clusters = n_clusters
        self.k_range = k_range
        self.evaluate_k_range = evaluate_k_range
        self.linkage = linkage
        self.n_components = n_components
        self.drop_constant_features = drop_constant_features
        self.random_state = random_state

        # 1. 加载各数据集划分
        self.splits_raw: Dict[str, pd.DataFrame] = {}
        self.input_sources: Dict[str, Optional[str]] = {}

        tr_df, tr_src = self._load_dataset(train_data, "train")
        self.splits_raw["train"] = tr_df
        self.input_sources["train"] = tr_src

        if val_data is not None:
            val_df, val_src = self._load_dataset(val_data, "val")
            self.splits_raw["val"] = val_df
            self.input_sources["val"] = val_src

        if test_data is not None:
            te_df, te_src = self._load_dataset(test_data, "test")
            self.splits_raw["test"] = te_df
            self.input_sources["test"] = te_src

        # 2. 解析特征列并执行审查
        excludes = list(exclude_cols) if exclude_cols else []
        if id_col:
            excludes.append(id_col)
        self.feature_cols = self._resolve_feature_columns(
            self.splits_raw["train"],
            feature_cols=feature_cols,
            exclude_cols=excludes,
        )
        self.audit_report = self._audit_inputs()

        const_cols = self.audit_report.get("constant_features", [])
        if const_cols and self.drop_constant_features:
            self.feature_cols = [c for c in self.feature_cols if c not in const_cols]
            if not self.feature_cols:
                raise ValueError("剔除零方差常量列后已无可用特征。")

        # 3. 运行时属性与结果容器
        self.scaler_: Optional[StandardScaler] = None
        self.model = None
        self.selected_k_: Optional[int] = None
        self.centers_scaled_: Optional[np.ndarray] = None
        self.centers_orig_: Optional[np.ndarray] = None

        self.main_result_df: Optional[pd.DataFrame] = None
        self.k_selection_df: Optional[pd.DataFrame] = None
        self.cluster_profiles_df: Optional[pd.DataFrame] = None
        self.cluster_centers_df: Optional[pd.DataFrame] = None
        self.explained_variance_df: Optional[pd.DataFrame] = None
        self.loadings_df: Optional[pd.DataFrame] = None
        self.model_diagnostics: Dict[str, Any] = {}
        self.run_manifest: Dict[str, Any] = {}
        self.saved_paths: Dict[str, str] = {}

    @staticmethod
    def _load_dataset(data: Union[str, Path, pd.DataFrame], split_name: str) -> Tuple[pd.DataFrame, Optional[str]]:
        if isinstance(data, pd.DataFrame):
            return data.copy(), None
        if isinstance(data, (str, Path)):
            path = Path(data)
            if not path.exists():
                raise FileNotFoundError(f"[{split_name}] 未找到输入文件: {path.resolve()}")
            if path.suffix.lower() != ".csv":
                raise ValueError(f"[{split_name}] 仅支持 .csv 文件输入，收到: {path.name}")
            return pd.read_csv(path), str(path)
        raise TypeError(f"[{split_name}] 不支持的数据输入类型 {type(data).__name__}，请传入 CSV 路径或 pd.DataFrame。")

    @staticmethod
    def _resolve_feature_columns(
        df: pd.DataFrame,
        feature_cols: Optional[List[str]],
        exclude_cols: List[str],
    ) -> List[str]:
        excluded = {c for c in exclude_cols if c is not None}
        if feature_cols is not None:
            resolved = [c for c in feature_cols if c not in excluded]
            missing = [c for c in resolved if c not in df.columns]
            if missing:
                raise KeyError(f"指定的特征列在数据中不存在: {missing}")
        else:
            resolved = [c for c in df.columns if c not in excluded]
        if not resolved:
            raise ValueError("解析后可用特征列为空，请检查 feature_cols 与 exclude_cols。")
        return resolved

    def _audit_inputs(self) -> Dict[str, Any]:
        report: Dict[str, Any] = {
            "splits_shape": {k: [int(v.shape[0]), int(v.shape[1])] for k, v in self.splits_raw.items()},
            "feature_count": len(self.feature_cols),
            "constant_features": [],
            "skewed_features": {},
            "outlier_features_iqr": {},
            "advisories": [],
        }
        if self.id_col and self.id_col in self.feature_cols:
            raise ValueError(f"[审查拦截] 标识列 '{self.id_col}' 不能留在特征列中。")

        for split_name, df in self.splits_raw.items():
            if df.empty:
                raise ValueError(f"[审查拦截] 数据集 '{split_name}' 行数为 0。")
            missing = [c for c in self.feature_cols if c not in df.columns]
            if missing:
                raise KeyError(f"[审查拦截] '{split_name}' 缺少必要特征列: {missing}")

            non_num = [c for c in self.feature_cols if not pd.api.types.is_numeric_dtype(df[c])]
            if non_num:
                raise TypeError(
                    f"[审查拦截] '{split_name}' 存在非数值特征列: {non_num}。"
                    f"请先调用 coding/preprocessing/02_strings_and_categorical 完成编码。"
                )

            nan_cols = {k: int(v) for k, v in df[self.feature_cols].isna().sum().items() if v > 0}
            if nan_cols:
                raise ValueError(
                    f"[审查拦截] '{split_name}' 存在未处理缺失值 (NaN): {nan_cols}。"
                    f"请先调用 coding/preprocessing/03_missing_and_outliers 完成插补。"
                )
            inf_cols = {c: int(np.isinf(df[c].values).sum()) for c in self.feature_cols if np.isinf(df[c].values).any()}
            if inf_cols:
                raise ValueError(f"[审查拦截] '{split_name}' 存在 ±Inf 异常值: {inf_cols}。")

        train_df = self.splits_raw["train"]
        n_train = len(train_df)

        def _advise(code: str, msg: str, hint: str):
            report["advisories"].append({"code": code, "message": msg, "suggestion": hint})
            warnings.warn(f"[数据审查提示 | {code}] {msg} 建议: {hint}", UserWarning, stacklevel=3)

        const_cols = [c for c in self.feature_cols if train_df[c].nunique(dropna=False) <= 1]
        if const_cols:
            report["constant_features"] = const_cols
            _advise(
                "CONSTANT_FEATURES",
                f"训练集存在零方差常量列: {const_cols}。",
                "建议使用 coding/preprocessing/01_eda_and_audit.detect_constant_columns 排查。",
            )

        active_cols = [c for c in self.feature_cols if c not in const_cols]
        skew_map = {c: round(float(train_df[c].skew()), 3) for c in active_cols if abs(float(train_df[c].skew())) > 1.0}
        if skew_map:
            report["skewed_features"] = skew_map
            _advise(
                "HIGH_SKEWNESS",
                f"检测到强偏态特征 (|skew|>1.0): {skew_map}（K-Means 与 PCA 均受偏态长尾影响）。",
                "可考虑先用 coding/preprocessing/04_transforms_and_scaling 做幂变换正态化。",
            )

        outlier_map = {}
        for c in active_cols:
            q1, q3 = train_df[c].quantile(0.25), train_df[c].quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                n_out = int(((train_df[c] < q1 - 1.5 * iqr) | (train_df[c] > q3 + 1.5 * iqr)).sum())
                if n_out / n_train > 0.05:
                    outlier_map[c] = n_out
        if outlier_map:
            report["outlier_features_iqr"] = outlier_map
            _advise(
                "OUTLIERS_DETECTED",
                f"以下特征存在超过 5% 的 IQR 离群点: {outlier_map}。",
                "欧氏聚类中心与 PCA 方差方向易被极值拉偏，建议在 coding/preprocessing/03_missing_and_outliers 中缩尾。",
            )

        if not self.standardize and len(active_cols) >= 2:
            stds = train_df[active_cols].std().replace(0, np.nan).dropna()
            if not stds.empty and stds.min() > 0 and (stds.max() / stds.min()) > 10.0:
                _advise(
                    "SCALE_DISPARITY",
                    f"特征标准差量纲悬殊 (max/min = {stds.max() / stds.min():.1f}x) 且当前关闭了 standardize。",
                    "量纲最大的特征会完全主导欧氏距离与主成分方差，建议开启 standardize=True。",
                )

        if self.model_type == "pca" and len(active_cols) < 2:
            raise ValueError("[审查拦截] PCA 至少需要 2 个有效特征列。")
        return report

    @staticmethod
    def _compute_centroids_and_wcss(X: np.ndarray, labels: np.ndarray, k: int) -> Tuple[np.ndarray, float]:
        centers = np.vstack([X[labels == c].mean(axis=0) for c in range(k)])
        wcss = float(sum(np.sum((X[labels == c] - centers[c]) ** 2) for c in range(k)))
        return centers, wcss

    def _evaluate_k_candidates(self, X_train: np.ndarray) -> Tuple[Optional[pd.DataFrame], int]:
        n_samples = len(X_train)
        k_low = max(2, int(self.k_range[0]))
        k_high = min(int(self.k_range[1]), n_samples - 1)

        if self.n_clusters is not None and not self.evaluate_k_range:
            return None, int(self.n_clusters)
        if k_high < k_low:
            if self.n_clusters is not None:
                return None, int(self.n_clusters)
            raise ValueError(f"训练样本数 ({n_samples}) 过少，无法在 k_range={self.k_range} 上执行聚类。")

        rows = []
        for k in range(k_low, k_high + 1):
            if self.model_type == "kmeans":
                m = KMeans(n_clusters=k, n_init="auto", random_state=self.random_state)
                labels = m.fit_predict(X_train)
                wcss = float(m.inertia_)
            else:
                m = AgglomerativeClustering(n_clusters=k, linkage=self.linkage)
                labels = m.fit_predict(X_train)
                _, wcss = self._compute_centroids_and_wcss(X_train, labels, k)

            if len(np.unique(labels)) < 2:
                continue
            sil = float(silhouette_score(X_train, labels))
            ch = float(calinski_harabasz_score(X_train, labels))
            db = float(davies_bouldin_score(X_train, labels))
            rows.append({
                "k": k,
                "inertia_wcss": wcss,
                "silhouette_score": sil,
                "calinski_harabasz_score": ch,
                "davies_bouldin_score": db,
            })

        if not rows:
            chosen = int(self.n_clusters) if self.n_clusters is not None else k_low
            return None, chosen

        k_df = pd.DataFrame(rows)
        if self.n_clusters is not None:
            chosen_k = int(self.n_clusters)
        else:
            best_idx = int(k_df["silhouette_score"].idxmax())
            chosen_k = int(k_df.loc[best_idx, "k"])

        k_df["is_selected"] = k_df["k"] == chosen_k
        return k_df, chosen_k

    def _assign_clusters(self, X_in: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """计算每个样本到各簇中心的欧氏距离，并返回 (簇标签, 完整距离矩阵)。"""
        dists = np.linalg.norm(X_in[:, None, :] - self.centers_scaled_[None, :, :], axis=2)
        labels = np.argmin(dists, axis=1)
        return labels, dists

    def _fit_clustering(self, X_splits_in: Dict[str, np.ndarray]):
        X_train_in = X_splits_in["train"]
        self.k_selection_df, chosen_k = self._evaluate_k_candidates(X_train_in)
        self.selected_k_ = chosen_k

        if self.model_type == "kmeans":
            self.model = KMeans(n_clusters=chosen_k, n_init="auto", random_state=self.random_state)
            train_labels = self.model.fit_predict(X_train_in)
            self.centers_scaled_ = np.asarray(self.model.cluster_centers_, dtype=float)
            train_wcss = float(self.model.inertia_)
        else:
            self.model = AgglomerativeClustering(n_clusters=chosen_k, linkage=self.linkage)
            train_labels = self.model.fit_predict(X_train_in)
            self.centers_scaled_, train_wcss = self._compute_centroids_and_wcss(X_train_in, train_labels, chosen_k)

        if self.scaler_ is not None:
            self.centers_orig_ = self.scaler_.inverse_transform(self.centers_scaled_)
        else:
            self.centers_orig_ = self.centers_scaled_.copy()

        # 主结果表：cluster_assignments.csv
        assign_frames = []
        for split_name in ("train", "val", "test"):
            if split_name not in self.splits_raw:
                continue
            df_s = self.splits_raw[split_name]
            X_s = X_splits_in[split_name]
            if split_name == "train":
                labels = train_labels
                _, dists = self._assign_clusters(X_s)
            else:
                labels, dists = self._assign_clusters(X_s)

            row_dict: Dict[str, Any] = {
                "split": [split_name] * len(df_s),
                "sample_index": df_s.index.to_numpy(),
            }
            if self.id_col:
                row_dict[self.id_col] = df_s[self.id_col].values
            row_dict["cluster_id"] = labels
            row_dict["dist_to_assigned_center"] = dists[np.arange(len(df_s)), labels]
            for c_idx in range(chosen_k):
                row_dict[f"dist_to_cluster_{c_idx}"] = dists[:, c_idx]
            assign_frames.append(pd.DataFrame(row_dict))
        self.main_result_df = pd.concat(assign_frames, ignore_index=True)

        # 内生表 1：cluster_profiles.csv（基于训练集原始尺度统计每个簇的特征画像）
        train_orig_df = self.splits_raw["train"][self.feature_cols].copy()
        train_orig_df["_cluster_id"] = train_labels
        profile_rows = []
        n_tr = len(train_orig_df)
        for c_id in range(chosen_k):
            sub = train_orig_df[train_orig_df["_cluster_id"] == c_id]
            rec: Dict[str, Any] = {
                "cluster_id": c_id,
                "n_samples_train": int(len(sub)),
                "ratio_train": round(float(len(sub) / n_tr), 4),
            }
            for col in self.feature_cols:
                rec[f"{col}_mean"] = float(sub[col].mean()) if len(sub) > 0 else np.nan
            profile_rows.append(rec)
        self.cluster_profiles_df = pd.DataFrame(profile_rows)

        # 内生表 2：cluster_centers.csv
        center_rows = []
        for space_name, arr in (("scaled", self.centers_scaled_), ("original", self.centers_orig_)):
            for c_id in range(chosen_k):
                rec = {"space": space_name, "cluster_id": c_id}
                for f_idx, col in enumerate(self.feature_cols):
                    rec[col] = float(arr[c_id, f_idx])
                center_rows.append(rec)
        self.cluster_centers_df = pd.DataFrame(center_rows)

        sil = float(silhouette_score(X_train_in, train_labels)) if len(np.unique(train_labels)) >= 2 else np.nan
        ch = float(calinski_harabasz_score(X_train_in, train_labels)) if len(np.unique(train_labels)) >= 2 else np.nan
        db = float(davies_bouldin_score(X_train_in, train_labels)) if len(np.unique(train_labels)) >= 2 else np.nan

        self.model_diagnostics = {
            "model_type": self.model_type,
            "standardize": self.standardize,
            "selected_k": chosen_k,
            "linkage": self.linkage if self.model_type == "hierarchical" else None,
            "train_inertia_wcss": round(train_wcss, 6),
            "train_silhouette_score": round(sil, 6) if not np.isnan(sil) else None,
            "train_calinski_harabasz": round(ch, 6) if not np.isnan(ch) else None,
            "train_davies_bouldin": round(db, 6) if not np.isnan(db) else None,
            "train_cluster_counts": {str(int(k)): int(v) for k, v in pd.Series(train_labels).value_counts().sort_index().items()},
        }

    def _fit_pca(self, X_splits_in: Dict[str, np.ndarray]):
        X_train_in = X_splits_in["train"]
        self.model = PCA(n_components=self.n_components, random_state=self.random_state)
        self.model.fit(X_train_in)

        n_comp = int(self.model.n_components_)
        pc_names = [f"PC{i + 1}" for i in range(n_comp)]

        # 主结果表：pca_scores.csv
        score_frames = []
        for split_name in ("train", "val", "test"):
            if split_name not in self.splits_raw:
                continue
            df_s = self.splits_raw[split_name]
            X_s = X_splits_in[split_name]
            Z = self.model.transform(X_s)
            X_rec = self.model.inverse_transform(Z)
            rec_err = np.mean((X_s - X_rec) ** 2, axis=1)

            row_dict: Dict[str, Any] = {
                "split": [split_name] * len(df_s),
                "sample_index": df_s.index.to_numpy(),
            }
            if self.id_col:
                row_dict[self.id_col] = df_s[self.id_col].values
            for i, pc in enumerate(pc_names):
                row_dict[pc] = Z[:, i]
            row_dict["reconstruction_mse"] = rec_err
            score_frames.append(pd.DataFrame(row_dict))
        self.main_result_df = pd.concat(score_frames, ignore_index=True)

        # 内生表 1：explained_variance.csv
        ev = np.asarray(self.model.explained_variance_, dtype=float)
        evr = np.asarray(self.model.explained_variance_ratio_, dtype=float)
        self.explained_variance_df = pd.DataFrame({
            "component": pc_names,
            "eigenvalue": ev,
            "explained_variance_ratio": evr,
            "cumulative_variance_ratio": np.cumsum(evr),
        })

        # 内生表 2：loadings.csv
        load_mat = np.asarray(self.model.components_.T, dtype=float)
        load_dict: Dict[str, Any] = {"feature": self.feature_cols}
        for i, pc in enumerate(pc_names):
            load_dict[pc] = load_mat[:, i]
        load_dict["communality"] = np.sum(load_mat ** 2, axis=1)
        self.loadings_df = pd.DataFrame(load_dict)

        self.model_diagnostics = {
            "model_type": "pca",
            "standardize": self.standardize,
            "n_components_requested": self.n_components,
            "n_components_retained": n_comp,
            "total_explained_variance_ratio": round(float(np.sum(evr)), 6),
            "train_mean_reconstruction_mse": round(
                float(self.main_result_df.loc[self.main_result_df["split"] == "train", "reconstruction_mse"].mean()), 6
            ),
        }

    def fit(self) -> "MCMUnsupervisedBaseline":
        X_train_raw = self.splits_raw["train"][self.feature_cols].values
        if self.standardize:
            self.scaler_ = StandardScaler().fit(X_train_raw)
        else:
            self.scaler_ = None

        X_splits_in = {
            s: (self.scaler_.transform(df[self.feature_cols].values) if self.scaler_ is not None else df[self.feature_cols].values)
            for s, df in self.splits_raw.items()
        }

        if self.model_type in {"kmeans", "hierarchical"}:
            self._fit_clustering(X_splits_in)
        else:
            self._fit_pca(X_splits_in)
        return self

    def transform(self, data: Union[str, Path, pd.DataFrame]) -> pd.DataFrame:
        """对未见数据进行同口径变换，输出簇分配或主成分得分。"""
        if self.model is None:
            raise RuntimeError("模型尚未训练，请先调用 fit() 或 run()。")
        df_new, _ = self._load_dataset(data, "transform_input")
        missing = [c for c in self.feature_cols if c not in df_new.columns]
        if missing:
            raise KeyError(f"输入缺少特征列: {missing}")

        X_raw = df_new[self.feature_cols].values
        X_in = self.scaler_.transform(X_raw) if self.scaler_ is not None else X_raw

        out = pd.DataFrame({"sample_index": df_new.index.to_numpy()})
        if self.id_col and self.id_col in df_new.columns:
            out[self.id_col] = df_new[self.id_col].values

        if self.model_type in {"kmeans", "hierarchical"}:
            labels, dists = self._assign_clusters(X_in)
            out["cluster_id"] = labels
            out["dist_to_assigned_center"] = dists[np.arange(len(df_new)), labels]
        else:
            Z = self.model.transform(X_in)
            for i in range(Z.shape[1]):
                out[f"PC{i + 1}"] = Z[:, i]
            X_rec = self.model.inverse_transform(Z)
            out["reconstruction_mse"] = np.mean((X_in - X_rec) ** 2, axis=1)
        return out

    def _compute_feature_summary(self) -> Dict[str, Dict[str, Dict[str, float]]]:
        summary: Dict[str, Dict[str, Dict[str, float]]] = {}
        for split_name, df in self.splits_raw.items():
            sub_summary: Dict[str, Dict[str, float]] = {}
            for col in self.feature_cols:
                s = df[col].astype(float)
                sub_summary[col] = {
                    "mean": round(float(s.mean()), 4),
                    "std": round(float(s.std(ddof=1)) if len(s) > 1 else 0.0, 4),
                    "min": round(float(s.min()), 4),
                    "max": round(float(s.max()), 4),
                }
            summary[split_name] = sub_summary
        return summary

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        prof = manifest["dataset_profile"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 无监督聚类与降维 Baseline 运行记录 ({self.model_type.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **特征数量**：`{len(self.feature_cols)}` | **标准化**：`{self.standardize}`",
            "",
            "## 1. 数据集输入摘要（无副本留存）",
            "",
        ]
        for s_name, cnt in prof["splits_row_count"].items():
            src = prof["input_sources"].get(s_name) or "In-Memory DataFrame"
            lines.append(f"- **`{s_name}`**：`{cnt}` 行（源：`{src}`）")

        lines.extend(["", "## 2. 输入审查提示", ""])
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部输入审查通过，无异常提示。")

        lines.extend(["", "## 3. 模型内生分析摘要", ""])
        if self.model_type in {"kmeans", "hierarchical"}:
            lines.extend([
                f"- **选定簇数 $K$**：`{diag.get('selected_k')}` | **训练集各簇样本数**：`{diag.get('train_cluster_counts')}`",
                f"- **WCSS (Inertia)**：`{diag.get('train_inertia_wcss')}` | **Silhouette 轮廓系数**：`{diag.get('train_silhouette_score')}`",
                f"- **Calinski-Harabasz**：`{diag.get('train_calinski_harabasz')}` | **Davies-Bouldin**：`{diag.get('train_davies_bouldin')}`",
            ])
        else:
            lines.extend([
                f"- **保留主成分数**：`{diag.get('n_components_retained')}`（请求：`{diag.get('n_components_requested')}`）",
                f"- **累计方差解释率**：`{diag.get('total_explained_variance_ratio')}`",
                f"- **训练集平均重构 MSE**：`{diag.get('train_mean_reconstruction_mse')}`",
            ])

        lines.extend(["", "## 4. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMUnsupervisedBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMUnsupervisedBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMUnsupervisedBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        if self.main_result_df is None:
            raise RuntimeError("尚无结果可保存，请先调用 fit() 或 run()。")

        target_root = Path(output_dir) if output_dir is not None else self.output_dir
        if target_root is None:
            raise ValueError("未指定 output_dir，请在初始化或 save() 时传入输出目录。")

        run_dir = target_root / self.run_name
        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        paths: Dict[str, str] = {}
        if self.model_type in {"kmeans", "hierarchical"}:
            main_path = run_dir / "cluster_assignments.csv"
            self.main_result_df.to_csv(main_path, index=False, encoding="utf-8")
            paths["cluster_assignments"] = str(main_path)

            prof_path = analysis_dir / "cluster_profiles.csv"
            self.cluster_profiles_df.to_csv(prof_path, index=False, encoding="utf-8")
            paths["cluster_profiles"] = str(prof_path)

            cent_path = analysis_dir / "cluster_centers.csv"
            self.cluster_centers_df.to_csv(cent_path, index=False, encoding="utf-8")
            paths["cluster_centers"] = str(cent_path)

            if self.k_selection_df is not None:
                k_path = analysis_dir / "k_selection.csv"
                self.k_selection_df.to_csv(k_path, index=False, encoding="utf-8")
                paths["k_selection"] = str(k_path)
        else:
            main_path = run_dir / "pca_scores.csv"
            self.main_result_df.to_csv(main_path, index=False, encoding="utf-8")
            paths["pca_scores"] = str(main_path)

            ev_path = analysis_dir / "explained_variance.csv"
            self.explained_variance_df.to_csv(ev_path, index=False, encoding="utf-8")
            paths["explained_variance"] = str(ev_path)

            load_path = analysis_dir / "loadings.csv"
            self.loadings_df.to_csv(load_path, index=False, encoding="utf-8")
            paths["loadings"] = str(load_path)

        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "clustering_and_dim_reduction",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "random_state": self.random_state,
            },
            "dataset_profile": {
                "input_sources": self.input_sources,
                "splits_row_count": {k: int(len(v)) for k, v in self.splits_raw.items()},
                "id_col": self.id_col,
                "feature_cols": self.feature_cols,
                "feature_summary": self._compute_feature_summary(),
            },
            "model_config": {
                "standardize": self.standardize,
                "n_clusters": self.n_clusters,
                "k_range": list(self.k_range),
                "linkage": self.linkage if self.model_type == "hierarchical" else None,
                "n_components": self.n_components if self.model_type == "pca" else None,
            },
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "clustering": "使用 cluster_assignments.csv 标记群组，结合 analysis/cluster_profiles.csv 命名各簇画像，用 analysis/k_selection.csv 绘制肘部法与轮廓系数图",
                "pca": "使用 pca_scores.csv 作为降维特征输入下游回归/聚类，结合 analysis/loadings.csv 解释主成分物理含义",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMUnsupervisedBaseline":
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    TRAIN_PATH = None
    VAL_PATH = None
    TEST_PATH = None
    OUTPUT_DIR = None
    ID_COL = "entity_id"
    SELECTED_MODEL = "kmeans"  # 可选: 'kmeans', 'hierarchical', 'pca'

    if TRAIN_PATH is None:
        rng = np.random.default_rng(42)
        c1 = rng.normal([10, 20, 5, 100], [1.5, 2.0, 0.8, 10], size=(60, 4))
        c2 = rng.normal([25, 45, 12, 220], [1.5, 2.0, 0.8, 12], size=(60, 4))
        c3 = rng.normal([40, 25, 20, 150], [1.8, 2.5, 1.0, 15], size=(60, 4))
        X_all = np.vstack([c1, c2, c3])
        perm = rng.permutation(len(X_all))
        df_demo = pd.DataFrame(X_all[perm], columns=["GDP_PC", "Edu_Idx", "Tech_Ratio", "Energy_Use"])
        df_demo.insert(0, ID_COL, [f"Region_{i + 1}" for i in range(len(df_demo))])

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            df_demo.iloc[:140].to_csv(tmp_path / "train.csv", index=False)
            df_demo.iloc[140:].to_csv(tmp_path / "val.csv", index=False)

            r_km = MCMUnsupervisedBaseline(
                train_data=tmp_path / "train.csv",
                val_data=tmp_path / "val.csv",
                id_col=ID_COL,
                model_type="kmeans",
                output_dir=tmp_path / "outputs",
            ).run()
            print("[✓] kmeans 演示产出：", r_km.saved_paths)
            print(r_km.k_selection_df.round(4).to_string(index=False))
            print(r_km.cluster_profiles_df.round(3).to_string(index=False))

            r_pca = MCMUnsupervisedBaseline(
                train_data=tmp_path / "train.csv",
                val_data=tmp_path / "val.csv",
                id_col=ID_COL,
                model_type="pca",
                n_components=0.85,
                output_dir=tmp_path / "outputs",
            ).run()
            print("\n[✓] pca 演示产出：", r_pca.saved_paths)
            print(r_pca.explained_variance_df.round(4).to_string(index=False))
    else:
        runner = MCMUnsupervisedBaseline(
            train_data=TRAIN_PATH,
            val_data=VAL_PATH,
            test_data=TEST_PATH,
            id_col=ID_COL,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/unsupervised",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
