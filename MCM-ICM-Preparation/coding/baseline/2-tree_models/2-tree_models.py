"""
MCM/ICM Baseline Series: 02 - Tree-based Models (纯数据处理与建模产出)

核心职责（已剥离绘图、LaTeX 与通用评估，独立单文件无外部 utils 依赖）：
1. 接收预先划分并预处理好的训练集、验证集（可选）与测试集（可选），内置支持 CSV 文件路径或 DataFrame；
2. 执行输入数据审查（阻断缺失/无穷/非数值异常，对偏态/离群/常量列/类别不平衡等提示调用 coding/preprocessing/）；
3. 支持回归/分类任务自适应识别，以及单次指定一种树模型（'rf' / 'dt' / 'et' / 'gbr' / 'hgb' / 可选 'xgb' / 'lgbm'）运行；
4. 在 train / val / test 上产出标准预测数据（含分类概率）；
5. 提取模型内生分析数据（MDI 重要性、Permutation 置换重要性、OOB 袋外得分、可选 K 折稳定度）并落盘至独立目录。
"""

import json
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from sklearn.ensemble import (
    ExtraTreesClassifier,
    ExtraTreesRegressor,
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.inspection import permutation_importance
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score
from sklearn.preprocessing import LabelEncoder
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


class MCMTreeBaseline:
    """
    树模型基准流水线（CSV/DataFrame 输入 + 单模型选择 + 预测数据与内生分析产物导出）
    """

    MODEL_FAMILIES = {"rf", "dt", "et", "gbr", "hgb", "xgb", "lgbm"}

    def __init__(
        self,
        train_data: Union[str, Path, pd.DataFrame],
        target_col: str,
        val_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        test_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        feature_cols: Optional[List[str]] = None,
        id_col: Optional[str] = None,
        exclude_cols: Optional[List[str]] = None,
        task_type: str = "auto",                  # 'auto', 'regression', 'classification'
        model_type: str = "rf",                   # 'rf', 'dt', 'et', 'gbr', 'hgb', 'xgb', 'lgbm'
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        random_state: int = 42,
        cv: int = 5,                              # 设为 <= 1 则跳过训练集 K 折交叉验证
        compute_permutation: bool = True,         # 是否计算置换重要性（有 val 时在 val 上计算）
        drop_constant_features: bool = True,
        # 树模型常用超参数
        n_estimators: int = 100,
        max_depth: Optional[int] = None,
        min_samples_split: int = 2,
        min_samples_leaf: int = 2,
        max_features: Optional[Union[str, int, float]] = "sqrt",
    ):
        """
        初始化树模型基准流水线。

        :param train_data: 训练集 CSV 路径或 DataFrame
        :param target_col: 目标变量列名
        :param val_data: 验证集 CSV 路径或 DataFrame（可选）
        :param test_data: 测试集 CSV 路径或 DataFrame（可选）
        :param feature_cols: 自变量特征列；为 None 时自动选取除目标列与排除列外的全部列
        :param id_col: 样本标识列（训练时剔除，保存预测结果时原样带回）
        :param exclude_cols: 额外排除的列名列表
        :param task_type: 'auto', 'regression', 'classification'
        :param model_type: 单次选择的树模型：'rf', 'dt', 'et', 'gbr', 'hgb', 'xgb'(可选), 'lgbm'(可选)
        :param output_dir: 输出根目录；保存时将写入 <output_dir>/<run_name>/
        :param run_name: 子文件夹名称，默认与 model_type 相同
        :param random_state: 随机种子
        :param cv: 训练集内部 K 折稳定度检验折数（<=1 时跳过）
        :param compute_permutation: 是否计算 Permutation Importance
        :param drop_constant_features: 是否自动剔除训练集中的零方差常量列
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")

        self.model_type = model_clean
        self.target_col = target_col
        self.id_col = id_col
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.random_state = random_state
        self.cv = cv
        self.compute_permutation = compute_permutation
        self.drop_constant_features = drop_constant_features

        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features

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

        # 2. 解析特征列与任务类型
        excludes = list(exclude_cols) if exclude_cols else []
        if id_col:
            excludes.append(id_col)
        self.feature_cols = self._resolve_feature_columns(
            self.splits_raw["train"],
            target_col=self.target_col,
            feature_cols=feature_cols,
            exclude_cols=excludes,
        )
        self.task_type = self._resolve_task_type(task_type)

        # 3. 输入质量审查
        self.audit_report = self._audit_inputs()

        const_cols = self.audit_report.get("constant_features", [])
        if const_cols and self.drop_constant_features:
            self.feature_cols = [c for c in self.feature_cols if c not in const_cols]
            if not self.feature_cols:
                raise ValueError("剔除零方差常量列后已无可用特征。")

        # 4. 运行时状态与产出属性
        self.classes_: Optional[np.ndarray] = None
        self._label_encoder: Optional[LabelEncoder] = None
        self.model = None
        self.oob_score_: Optional[float] = None
        self.predictions_df: Optional[pd.DataFrame] = None
        self.feature_importance_df: Optional[pd.DataFrame] = None
        self.cv_scores_df: Optional[pd.DataFrame] = None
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
        target_col: str,
        feature_cols: Optional[List[str]],
        exclude_cols: List[str],
    ) -> List[str]:
        if target_col not in df.columns:
            raise KeyError(f"目标列 '{target_col}' 不存在于输入数据中，当前列: {list(df.columns)}")
        excluded = {target_col} | {c for c in exclude_cols if c is not None}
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

    def _resolve_task_type(self, task_type: str) -> str:
        task_clean = task_type.lower()
        if task_clean in {"regression", "classification"}:
            return task_clean
        if task_clean != "auto":
            raise ValueError(f"未知的 task_type: '{task_type}'，可选: 'auto', 'regression', 'classification'")

        target_series = self.splits_raw["train"][self.target_col]
        if not pd.api.types.is_numeric_dtype(target_series):
            return "classification"

        n_unique = target_series.nunique(dropna=True)
        n_total = len(target_series)
        if n_unique == n_total and n_unique > 2:
            return "regression"
        if n_unique <= 10:
            non_na = target_series.dropna().values
            if len(non_na) > 0 and np.all(np.mod(non_na, 1) == 0):
                return "classification"
        return "regression"

    def _audit_inputs(self) -> Dict[str, Any]:
        """输入数据审查：阻断致命异常，并对需要预处理的问题给出 coding/preprocessing/ 指引。"""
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
            required = self.feature_cols + [self.target_col]
            missing = [c for c in required if c not in df.columns]
            if missing:
                raise KeyError(f"[审查拦截] '{split_name}' 缺少必要列: {missing}")

            non_num = [c for c in self.feature_cols if not pd.api.types.is_numeric_dtype(df[c])]
            if non_num:
                raise TypeError(
                    f"[审查拦截] '{split_name}' 存在非数值特征列: {non_num}。"
                    f"请先调用 coding/preprocessing/02_strings_and_categorical 完成编码。"
                )

            if self.task_type == "regression" and not pd.api.types.is_numeric_dtype(df[self.target_col]):
                raise TypeError(f"[审查拦截] 回归目标列 '{self.target_col}' 在 '{split_name}' 中为非数值类型。")

            nan_cols = {k: int(v) for k, v in df[required].isna().sum().items() if v > 0}
            if nan_cols:
                raise ValueError(
                    f"[审查拦截] '{split_name}' 存在未处理缺失值 (NaN): {nan_cols}。"
                    f"请先调用 coding/preprocessing/03_missing_and_outliers 完成插补。"
                )

            num_cols = [c for c in required if pd.api.types.is_numeric_dtype(df[c])]
            inf_cols = {c: int(np.isinf(df[c].values).sum()) for c in num_cols if np.isinf(df[c].values).any()}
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
                f"检测到强偏态特征 (|skew|>1.0): {skew_map}（树模型对单调偏态不敏感，如同时做线性对比可在 preprocessing/04 中处理）。",
                "参考 coding/preprocessing/04_transforms_and_scaling。",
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
                "若存在极端采集脏数据，建议使用 coding/preprocessing/03_missing_and_outliers.winsorize_iqr 处理。",
            )

        if self.task_type == "classification":
            vc = train_df[self.target_col].value_counts(normalize=True)
            if not vc.empty and vc.min() < 0.10:
                _advise(
                    "CLASS_IMBALANCE",
                    f"分类目标存在类别不平衡，最小类别占比仅 {vc.min() * 100:.1f}%。",
                    "下游评估请重点关注 F1-Score 与 ROC-AUC。",
                )
            train_classes = set(train_df[self.target_col].unique())
            for split_name in ("val", "test"):
                if split_name in self.splits_raw:
                    unseen = set(self.splits_raw[split_name][self.target_col].unique()) - train_classes
                    if unseen:
                        _advise(
                            "UNSEEN_TARGET_CLASSES",
                            f"'{split_name}' 出现训练集未见的类别标签: {sorted(unseen)}。",
                            "请检查上游分层切分是否正确。",
                        )

        return report

    def _instantiate_model(self, enable_oob: bool = True):
        is_reg = self.task_type == "regression"

        if self.model_type == "rf":
            cls = RandomForestRegressor if is_reg else RandomForestClassifier
            return cls(
                n_estimators=self.n_estimators,
                max_depth=self.max_depth,
                min_samples_split=self.min_samples_split,
                min_samples_leaf=self.min_samples_leaf,
                max_features=self.max_features,
                random_state=self.random_state,
                oob_score=enable_oob,
                n_jobs=-1,
            )
        if self.model_type == "dt":
            cls = DecisionTreeRegressor if is_reg else DecisionTreeClassifier
            return cls(
                max_depth=self.max_depth,
                min_samples_split=self.min_samples_split,
                min_samples_leaf=self.min_samples_leaf,
                max_features=self.max_features,
                random_state=self.random_state,
            )
        if self.model_type == "et":
            cls = ExtraTreesRegressor if is_reg else ExtraTreesClassifier
            return cls(
                n_estimators=self.n_estimators,
                max_depth=self.max_depth,
                min_samples_split=self.min_samples_split,
                min_samples_leaf=self.min_samples_leaf,
                max_features=self.max_features,
                random_state=self.random_state,
                oob_score=enable_oob,
                bootstrap=enable_oob,
                n_jobs=-1,
            )
        if self.model_type == "gbr":
            cls = GradientBoostingRegressor if is_reg else GradientBoostingClassifier
            return cls(
                n_estimators=self.n_estimators,
                max_depth=self.max_depth if self.max_depth is not None else 3,
                min_samples_split=self.min_samples_split,
                min_samples_leaf=self.min_samples_leaf,
                random_state=self.random_state,
            )
        if self.model_type == "hgb":
            cls = HistGradientBoostingRegressor if is_reg else HistGradientBoostingClassifier
            return cls(
                max_iter=self.n_estimators,
                max_depth=self.max_depth,
                min_samples_leaf=self.min_samples_leaf,
                random_state=self.random_state,
            )
        if self.model_type == "xgb":
            try:
                from xgboost import XGBClassifier, XGBRegressor
            except ImportError as exc:
                raise ImportError(
                    "模型 'xgb' 需要安装可选依赖 xgboost，请执行 `pip install xgboost` 或改用内置零依赖模型 'hgb' / 'gbr'。"
                ) from exc
            cls = XGBRegressor if is_reg else XGBClassifier
            kwargs: Dict[str, Any] = {
                "n_estimators": self.n_estimators,
                "max_depth": self.max_depth if self.max_depth is not None else 6,
                "random_state": self.random_state,
                "n_jobs": -1,
                "verbosity": 0,
            }
            if not is_reg:
                kwargs["eval_metric"] = "logloss"
            return cls(**kwargs)
        if self.model_type == "lgbm":
            try:
                from lightgbm import LGBMClassifier, LGBMRegressor
            except ImportError as exc:
                raise ImportError(
                    "模型 'lgbm' 需要安装可选依赖 lightgbm，请执行 `pip install lightgbm` 或改用内置零依赖模型 'hgb' / 'gbr'。"
                ) from exc
            cls = LGBMRegressor if is_reg else LGBMClassifier
            return cls(
                n_estimators=self.n_estimators,
                max_depth=self.max_depth if self.max_depth is not None else -1,
                min_child_samples=self.min_samples_leaf,
                random_state=self.random_state,
                n_jobs=-1,
                verbose=-1,
            )
        raise ValueError(f"不支持的模型标识: {self.model_type}")

    def _get_cv_splitter(self, y_train: np.ndarray):
        if self.cv is None or self.cv < 2:
            return None
        effective_cv = min(self.cv, len(y_train))
        if effective_cv < 2:
            return None
        if self.task_type == "classification":
            counts = pd.Series(y_train).value_counts()
            if (counts >= effective_cv).all() and len(counts) > 1:
                return StratifiedKFold(n_splits=effective_cv, shuffle=True, random_state=self.random_state)
        return KFold(n_splits=effective_cv, shuffle=True, random_state=self.random_state)

    def _decode_predictions(self, y_pred_raw: np.ndarray) -> np.ndarray:
        if self._label_encoder is not None:
            return self._label_encoder.inverse_transform(np.asarray(y_pred_raw, dtype=int))
        return y_pred_raw

    def _get_decoded_classes(self) -> Optional[np.ndarray]:
        if not hasattr(self.model, "classes_"):
            return None
        if self._label_encoder is not None:
            return self._label_encoder.inverse_transform(np.asarray(self.model.classes_, dtype=int))
        return self.model.classes_

    def _predict_split_frame(self, split_name: str, df: pd.DataFrame) -> pd.DataFrame:
        X = df[self.feature_cols]
        y_true = df[self.target_col].values
        y_pred = self._decode_predictions(self.model.predict(X))

        out_dict: Dict[str, Any] = {
            "split": [split_name] * len(y_true),
            "sample_index": df.index.to_numpy(),
        }
        if self.id_col:
            out_dict[self.id_col] = df[self.id_col].values
        out_dict["y_true"] = y_true
        out_dict["y_pred"] = y_pred
        if self.task_type == "regression":
            out_dict["residual"] = y_true - y_pred

        if self.task_type == "classification" and hasattr(self.model, "predict_proba"):
            y_prob = self.model.predict_proba(X)
            cls_labels = self._get_decoded_classes()
            for idx, cls_label in enumerate(cls_labels):
                out_dict[f"prob_{cls_label}"] = y_prob[:, idx]

        return pd.DataFrame(out_dict)

    def _extract_feature_importance(self) -> Optional[pd.DataFrame]:
        if self.model is None:
            return None

        has_mdi = hasattr(self.model, "feature_importances_")
        if not has_mdi and not self.compute_permutation:
            return None

        mdi_vals = self.model.feature_importances_ if has_mdi else np.full(len(self.feature_cols), np.nan)
        fi_df = pd.DataFrame({
            "feature": self.feature_cols,
            "mdi_importance": mdi_vals,
        })

        perm_split = None
        if self.compute_permutation:
            perm_split = "val" if "val" in self.splits_raw else "train"
            eval_df = self.splits_raw[perm_split]
            y_eval = eval_df[self.target_col].values
            if self._label_encoder is not None:
                y_eval = self._label_encoder.transform(y_eval)
            scoring = "r2" if self.task_type == "regression" else "accuracy"
            try:
                perm_res = permutation_importance(
                    self.model,
                    eval_df[self.feature_cols],
                    y_eval,
                    n_repeats=5,
                    random_state=self.random_state,
                    scoring=scoring,
                )
                fi_df["permutation_mean"] = perm_res.importances_mean
                fi_df["permutation_std"] = perm_res.importances_std
            except Exception:
                fi_df["permutation_mean"] = np.nan
                fi_df["permutation_std"] = np.nan

        if not has_mdi and (
            "permutation_mean" not in fi_df.columns or fi_df["permutation_mean"].isna().all()
        ):
            self.model_diagnostics["permutation_split_used"] = perm_split
            return None

        self.model_diagnostics["permutation_split_used"] = perm_split
        if has_mdi:
            fi_df = fi_df.sort_values(by="mdi_importance", ascending=False).reset_index(drop=True)
            fi_df["rank_mdi"] = pd.Series(np.arange(1, len(fi_df) + 1), dtype="Int64")
            total_mdi = float(fi_df["mdi_importance"].sum())
            fi_df["cumulative_ratio"] = fi_df["mdi_importance"].cumsum() / (total_mdi if total_mdi > 0 else 1.0)
        else:
            if "permutation_mean" in fi_df.columns and not fi_df["permutation_mean"].isna().all():
                fi_df = fi_df.sort_values(by="permutation_mean", ascending=False, na_position="last").reset_index(drop=True)
            fi_df["rank_mdi"] = pd.Series([pd.NA] * len(fi_df), dtype="Int64")
            fi_df["cumulative_ratio"] = np.nan

        if "permutation_mean" in fi_df.columns and not fi_df["permutation_mean"].isna().all():
            fi_df["rank_permutation"] = fi_df["permutation_mean"].rank(ascending=False, method="min").astype("Int64")
        else:
            fi_df["rank_permutation"] = pd.Series([pd.NA] * len(fi_df), dtype="Int64")
        col_order = [
            c for c in [
                "feature", "mdi_importance", "rank_mdi",
                "permutation_mean", "permutation_std", "rank_permutation", "cumulative_ratio",
            ] if c in fi_df.columns
        ]
        return fi_df[col_order]

    def _extract_tree_complexity(self) -> Dict[str, Any]:
        """提取实际拟合后的树结构复杂度摘要。"""
        if self.model is None:
            return {}
        if self.model_type == "dt":
            d = int(self.model.get_depth())
            leaves = int(self.model.get_n_leaves())
            return {
                "n_trees_fitted": 1,
                "actual_max_depth": d,
                "avg_tree_depth": float(d),
                "avg_n_leaves": float(leaves),
            }
        if hasattr(self.model, "estimators_"):
            est_arr = np.asarray(self.model.estimators_, dtype=object).ravel()
            depths = [int(t.get_depth()) for t in est_arr if hasattr(t, "get_depth")]
            leaves = [int(t.get_n_leaves()) for t in est_arr if hasattr(t, "get_n_leaves")]
            if depths:
                return {
                    "n_trees_fitted": len(depths),
                    "actual_max_depth": int(max(depths)),
                    "avg_tree_depth": round(float(np.mean(depths)), 2),
                    "avg_n_leaves": round(float(np.mean(leaves)), 2),
                }
        return {}

    def fit(self) -> "MCMTreeBaseline":
        """执行模型拟合、各划分预测以及特征重要性/OOB/CV 内生信息提取。"""
        train_df = self.splits_raw["train"]
        X_train = train_df[self.feature_cols]
        y_train = train_df[self.target_col].values

        if self.task_type == "classification":
            self.classes_ = np.unique(y_train)
            if self.model_type == "xgb":
                self._label_encoder = LabelEncoder()
                y_fit = self._label_encoder.fit_transform(y_train)
            else:
                self._label_encoder = None
                y_fit = y_train
        else:
            self._label_encoder = None
            y_fit = y_train

        self.model = self._instantiate_model(enable_oob=True)
        self.model.fit(X_train, y_fit)

        if hasattr(self.model, "oob_score_"):
            self.oob_score_ = float(self.model.oob_score_)

        pred_frames = [
            self._predict_split_frame(s, self.splits_raw[s])
            for s in ("train", "val", "test")
            if s in self.splits_raw
        ]
        self.predictions_df = pd.concat(pred_frames, ignore_index=True)

        self.model_diagnostics = {
            "model_type": self.model_type,
            "task_type": self.task_type,
            "n_train": int(len(train_df)),
            "n_features": int(len(self.feature_cols)),
            "classes": self.classes_.tolist() if self.classes_ is not None else None,
            "oob_score": self.oob_score_,
            "tree_complexity_summary": self._extract_tree_complexity(),
            "hyperparameters": {
                "n_estimators": self.n_estimators if self.model_type != "dt" else None,
                "max_depth": self.max_depth,
                "min_samples_split": self.min_samples_split,
                "min_samples_leaf": self.min_samples_leaf,
                "max_features": self.max_features,
                "random_state": self.random_state,
            },
        }

        cv_splitter = self._get_cv_splitter(y_fit)
        if cv_splitter is not None:
            scoring = "r2" if self.task_type == "regression" else "accuracy"
            try:
                cv_model = self._instantiate_model(enable_oob=False)
                scores = cross_val_score(cv_model, X_train, y_fit, cv=cv_splitter, scoring=scoring)
                self.cv_scores_df = pd.DataFrame({
                    "fold": np.arange(1, len(scores) + 1),
                    "scoring": scoring,
                    "score": scores,
                })
                self.model_diagnostics["cv_scoring"] = scoring
                self.model_diagnostics["cv_mean"] = float(np.mean(scores))
                self.model_diagnostics["cv_std"] = float(np.std(scores))
            except Exception:
                self.cv_scores_df = None

        self.feature_importance_df = self._extract_feature_importance()
        return self

    def predict(self, data: Union[str, Path, pd.DataFrame]) -> pd.DataFrame:
        """对未见数据（CSV 路径或 DataFrame）执行预测并返回标准化预测表。"""
        if self.model is None:
            raise RuntimeError("模型尚未训练，请先调用 fit() 或 run()。")

        df_new, _ = self._load_dataset(data, "predict_input")
        missing = [c for c in self.feature_cols if c not in df_new.columns]
        if missing:
            raise KeyError(f"预测输入缺少特征列: {missing}")

        X_new = df_new[self.feature_cols]
        y_pred = self._decode_predictions(self.model.predict(X_new))
        out = pd.DataFrame({"y_pred": y_pred})

        if self.id_col and self.id_col in df_new.columns:
            out.insert(0, self.id_col, df_new[self.id_col].values)

        if self.task_type == "classification" and hasattr(self.model, "predict_proba"):
            y_prob = self.model.predict_proba(X_new)
            cls_labels = self._get_decoded_classes()
            for idx, cls_label in enumerate(cls_labels):
                out[f"prob_{cls_label}"] = y_prob[:, idx]
        return out

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMTreeBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMTreeBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMTreeBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def _compute_target_summary(self) -> Dict[str, Dict[str, Any]]:
        summary: Dict[str, Dict[str, Any]] = {}
        for split_name, df in self.splits_raw.items():
            s = df[self.target_col]
            if self.task_type == "regression":
                sf = s.astype(float)
                summary[split_name] = {
                    "mean": round(float(sf.mean()), 6),
                    "std": round(float(sf.std(ddof=1)) if len(sf) > 1 else 0.0, 6),
                    "min": round(float(sf.min()), 6),
                    "median": round(float(sf.median()), 6),
                    "max": round(float(sf.max()), 6),
                }
            else:
                vc = s.value_counts()
                total = max(len(s), 1)
                summary[split_name] = {
                    "class_counts": {str(k): int(v) for k, v in vc.items()},
                    "class_ratios": {str(k): round(float(v / total), 4) for k, v in vc.items()},
                }
        return summary

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        prof = manifest["dataset_profile"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 树模型 Baseline 运行记录 ({self.model_type.upper()} / {self.task_type} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **目标列**：`{self.target_col}` | **任务类型**：`{self.task_type}` | **样本 ID 列**：`{self.id_col or '无 (使用 sample_index)'}`",
            f"- **特征数量**：`{len(self.feature_cols)}`",
            "",
            "## 1. 数据集输入与目标分布摘要（无副本留存）",
            "",
        ]
        if self.task_type == "regression":
            lines.extend([
                "| 划分 | 样本数 | 源路径 | Mean | Std | Min | Median | Max |",
                "| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: |",
            ])
            for s_name, cnt in prof["splits_row_count"].items():
                ts = prof["target_summary"].get(s_name, {})
                src = prof["input_sources"].get(s_name) or "In-Memory DataFrame"
                lines.append(
                    f"| `{s_name}` | {cnt} | `{src}` | {ts.get('mean')} | {ts.get('std')} | {ts.get('min')} | {ts.get('median')} | {ts.get('max')} |"
                )
        else:
            lines.extend([
                "| 划分 | 样本数 | 源路径 | 类别分布 (Count) |",
                "| :--- | ---: | :--- | :--- |",
            ])
            for s_name, cnt in prof["splits_row_count"].items():
                ts = prof["target_summary"].get(s_name, {})
                src = prof["input_sources"].get(s_name) or "In-Memory DataFrame"
                lines.append(f"| `{s_name}` | {cnt} | `{src}` | `{ts.get('class_counts')}` |")

        lines.extend(["", "## 2. 输入审查提示", ""])
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部输入审查通过，无异常提示。")

        comp = diag.get("tree_complexity_summary") or {}
        lines.extend([
            "",
            "## 3. 模型内生诊断摘要（过程分数与双轨特征重要性）",
            "",
            f"- **OOB 袋外得分**：`{diag.get('oob_score')}`",
            f"- **训练集 CV 得分**：`{diag.get('cv_mean')}` ± `{diag.get('cv_std')}`（指标：`{diag.get('cv_scoring')}`）",
            f"- **置换重要性评估集**：`{diag.get('permutation_split_used')}`",
            f"- **实际树结构复杂度**：树棵数 `{comp.get('n_trees_fitted')}`，最大深度 `{comp.get('actual_max_depth')}`，平均深度 `{comp.get('avg_tree_depth')}`，平均叶节点数 `{comp.get('avg_n_leaves')}`",
        ])

        if self.feature_importance_df is not None and not self.feature_importance_df.empty:
            lines.extend([
                "",
                "### Top 5 双轨特征重要性（MDI vs Permutation）",
                "",
                "| Feature | MDI | Rank(MDI) | Perm Mean ± Std | Rank(Perm) | Cum Ratio |",
                "| :--- | ---: | ---: | :--- | ---: | ---: |",
            ])
            for _, r in self.feature_importance_df.head(5).iterrows():
                mdi_val = r.get("mdi_importance", np.nan)
                mdi_str = f"{mdi_val:.4f}" if pd.notna(mdi_val) else "--"
                rm = r.get("rank_mdi", pd.NA)
                rm_str = str(int(rm)) if pd.notna(rm) else "--"
                pm = r.get("permutation_mean", np.nan)
                ps = r.get("permutation_std", np.nan)
                p_str = f"{pm:.4f} ± {ps:.4f}" if pd.notna(pm) else "--"
                rp = r.get("rank_permutation", pd.NA)
                rp_str = str(int(rp)) if pd.notna(rp) else "--"
                cr = r.get("cumulative_ratio", np.nan)
                cr_str = f"{cr * 100:.1f}%" if pd.notna(cr) else "--"
                lines.append(
                    f"| `{r['feature']}` | {mdi_str} | {rm_str} | {p_str} | {rp_str} | {cr_str} |"
                )

        lines.extend(["", "## 4. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        """将预测结果、特征重要性、CV 明细与双总账 (run_manifest.json + run_report.md) 保存至 <output_dir>/<run_name>/。"""
        if self.predictions_df is None:
            raise RuntimeError("尚无结果可保存，请先调用 fit() 或 run()。")

        target_root = Path(output_dir) if output_dir is not None else self.output_dir
        if target_root is None:
            raise ValueError("未指定 output_dir，请在初始化或 save() 时传入输出目录。")

        run_dir = target_root / self.run_name
        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        pred_path = run_dir / "predictions.csv"
        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"
        self.predictions_df.to_csv(pred_path, index=False, encoding="utf-8")

        paths: Dict[str, str] = {"predictions": str(pred_path)}
        if self.feature_importance_df is not None:
            fi_path = analysis_dir / "feature_importance.csv"
            self.feature_importance_df.to_csv(fi_path, index=False, encoding="utf-8")
            paths["feature_importance"] = str(fi_path)
        if self.cv_scores_df is not None:
            cv_path = analysis_dir / "cv_scores.csv"
            self.cv_scores_df.to_csv(cv_path, index=False, encoding="utf-8")
            paths["cv_scores"] = str(cv_path)
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "tree_models",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "random_state": self.random_state,
            },
            "dataset_profile": {
                "input_sources": self.input_sources,
                "splits_row_count": {k: int(len(v)) for k, v in self.splits_raw.items()},
                "task_type": self.task_type,
                "target_col": self.target_col,
                "id_col": self.id_col,
                "feature_cols": self.feature_cols,
                "target_summary": self._compute_target_summary(),
            },
            "model_config": self.model_diagnostics.get("hyperparameters", {}),
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "evaluation": "读取 predictions.csv 按 split (train/val/test) 分组计算回归或分类指标与泛化差距",
                "error_slicing": "通过 sample_index 或 id_col 与原输入 CSV 关联，定位高误差/误分类样本",
                "model_interpretation": "读取 analysis/feature_importance.csv 对比 MDI 与 Permutation 双轨排名并结合 cumulative_ratio 做特征筛选",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMTreeBaseline":
        """一键执行：拟合 -> 预测 -> 保存全部产物。"""
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例（换模型只需修改 SELECTED_MODEL 并重复调用，结果自动分目录保存）
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    # >>> 比赛实战配置区：修改为真实 CSV 路径与目标输出目录 <<<
    TRAIN_PATH = None   # 例如: "data/processed/train.csv"
    VAL_PATH = None     # 例如: "data/processed/val.csv"
    TEST_PATH = None    # 例如: "data/processed/test.csv"
    OUTPUT_DIR = None   # 例如: "outputs/tree_models"
    TARGET_COL = "Continuous_Target"
    ID_COL = "sample_id"
    SELECTED_MODEL = "rf"  # 每次选一个: "rf", "dt", "et", "gbr", "hgb", "xgb", "lgbm"

    if TRAIN_PATH is None:
        rng = np.random.default_rng(42)
        n = 240
        X1 = rng.uniform(10, 50, n)
        X2 = rng.exponential(scale=5, size=n)
        X3 = rng.normal(0, 1, n)
        X4 = rng.uniform(1, 10, n)
        y = 3.5 * np.sin(X1 / 10.0) + 1.2 * (X2 ** 0.8) + 2.0 * X3 * (X4 > 5) + rng.normal(0, 1.5, n)

        full_df = pd.DataFrame({
            ID_COL: np.arange(1, n + 1),
            "Feature_A": X1,
            "Feature_B": X2,
            "Feature_C": X3,
            "Feature_D": X4,
            TARGET_COL: y,
        })

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            full_df.iloc[:160].to_csv(tmp_path / "train.csv", index=False)
            full_df.iloc[160:200].to_csv(tmp_path / "val.csv", index=False)
            full_df.iloc[200:].to_csv(tmp_path / "test.csv", index=False)

            for model_choice in ["rf", "gbr"]:
                runner = MCMTreeBaseline(
                    train_data=tmp_path / "train.csv",
                    val_data=tmp_path / "val.csv",
                    test_data=tmp_path / "test.csv",
                    target_col=TARGET_COL,
                    id_col=ID_COL,
                    model_type=model_choice,
                    output_dir=tmp_path / "outputs",
                ).run()
                print(f"[✓] 模型 '{model_choice}' 运行完成，产出文件：")
                for k, v in runner.saved_paths.items():
                    print(f"    - {k:<18}: {v}")
            print("\n[预览] 最后一次模型的 predictions.csv 前 5 行：")
            print(runner.predictions_df.head(5).round(4).to_string(index=False))
            print("\n[预览] feature_importance.csv：")
            print(runner.feature_importance_df.round(4).to_string(index=False))
    else:
        runner = MCMTreeBaseline(
            train_data=TRAIN_PATH,
            val_data=VAL_PATH,
            test_data=TEST_PATH,
            target_col=TARGET_COL,
            id_col=ID_COL,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/tree_models",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
