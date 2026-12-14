"""
MCM/ICM Baseline Series: 04 - Generalized & Regularized Linear Models (纯数据处理与建模产出)

核心职责（已剥离绘图、LaTeX 与通用评估，独立单文件设计）：
1. 接收预先划分并预处理好的训练集、验证集（可选）与测试集（可选），内置支持 CSV 路径或 DataFrame；
2. 执行输入数据审查（阻断缺失/无穷/非数值/ID泄露等异常；提示偏态、离群、量纲悬殊、类别不平衡等调用 coding/preprocessing/）；
3. 支持单次选择一种广义/正则化线性模型：
   - 'logistic': 逻辑回归分类基准（支持二分类与多分类，自动交叉验证寻优 C，输出类别概率与优势比 Odds Ratio）
   - 'ridge':    L2 岭回归（专治强多重共线性）
   - 'lasso':    L1 套索回归（兼顾连续预测与稀疏特征筛选）
   - 'elasticnet': L1+L2 弹性网回归
   - 'dummy':    零规则基线（回归均值/中位数，分类先验多数类）
4. 【特别保留】回归模式下支持 `target_transform`（None / 'log' / 'boxcox' / 'sqrt'），
   仅在训练集拟合变换参数，预测后自动精确逆变换还原回原始物理量纲；
5. 产出 predictions.csv、coefficients.csv、regularization_cv.csv 与双总账 (run_manifest.json + run_report.md)。
"""

import json
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import scipy.stats as stats
import statsmodels.api as sm
from scipy.special import inv_boxcox
from sklearn.dummy import DummyClassifier, DummyRegressor
from sklearn.linear_model import ElasticNet, Lasso, LogisticRegression, Ridge
from sklearn.model_selection import KFold, StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler


class MCMGeneralizedLinearBaseline:
    """
    广义线性分类与正则化回归基准流水线（单模型选择 + 预测结果与内生分析产物导出）
    """

    MODEL_FAMILIES = {"logistic", "ridge", "lasso", "elasticnet", "dummy"}
    TARGET_TRANSFORMS = {None, "log", "boxcox", "sqrt"}

    def __init__(
        self,
        train_data: Union[str, Path, pd.DataFrame],
        target_col: str,
        val_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        test_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        feature_cols: Optional[List[str]] = None,
        id_col: Optional[str] = None,
        exclude_cols: Optional[List[str]] = None,
        model_type: str = "logistic",             # 'logistic', 'ridge', 'lasso', 'elasticnet', 'dummy'
        task_type: str = "auto",                  # 'auto', 'regression', 'classification' (主要针对 dummy)
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        standardize: bool = True,                 # 正则化与逻辑回归强烈建议开启（仅在训练集拟合）
        auto_tune: bool = True,                   # 是否通过训练集交叉验证自动寻优 alpha / C
        alpha: float = 1.0,                       # ridge/lasso/elasticnet 在 auto_tune=False 时使用的惩罚系数
        C: float = 1.0,                           # logistic 在 auto_tune=False 时使用的逆正则强度
        l1_ratio: float = 0.5,                    # elasticnet 的 L1 比例，或 logistic 的 L1 比例 (0.0=L2, 1.0=L1)
        cv: int = 5,
        class_weight: Optional[Union[str, Dict[Any, float]]] = None,
        dummy_strategy: Optional[str] = None,     # 回归默认 'mean'，分类默认 'prior'
        target_transform: Optional[str] = None,   # 回归模式可选: None, 'log', 'boxcox', 'sqrt'
        drop_constant_features: bool = True,
        compute_logit_pvalues: bool = True,       # 二分类 logistic 时尝试附带无正则 Logit 的 p 值参考
        max_iter: int = 2000,
        random_state: int = 42,
    ):
        """
        初始化广义线性分类与正则化回归基准模型。
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")
        if target_transform not in self.TARGET_TRANSFORMS:
            raise ValueError(f"未知的 target_transform: '{target_transform}'，可选为: {self.TARGET_TRANSFORMS}")

        self.model_type = model_clean
        self.target_col = target_col
        self.id_col = id_col
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.standardize = standardize
        self.auto_tune = auto_tune
        self.alpha = alpha
        self.C = C
        self.l1_ratio = l1_ratio
        self.cv = cv
        self.class_weight = class_weight
        self.dummy_strategy = dummy_strategy
        self.target_transform = target_transform
        self.drop_constant_features = drop_constant_features
        self.compute_logit_pvalues = compute_logit_pvalues
        self.max_iter = max_iter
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

        if self.task_type == "classification" and self.target_transform is not None:
            warnings.warn("[配置提示] 分类任务不使用 target_transform，已自动忽略。", UserWarning)
            self.target_transform = None

        # 3. 输入数据审查
        self.audit_report = self._audit_inputs()

        const_cols = self.audit_report.get("constant_features", [])
        if const_cols and self.drop_constant_features:
            self.feature_cols = [c for c in self.feature_cols if c not in const_cols]
            if not self.feature_cols:
                raise ValueError("剔除零方差常量列后已无可用特征。")

        # 4. 运行时状态与结果容器
        self.scaler_: Optional[StandardScaler] = None
        self.target_shift_: float = 0.0
        self.boxcox_lambda_: Optional[float] = None
        self.classes_: Optional[np.ndarray] = None
        self.best_param_name_: Optional[str] = None
        self.best_param_value_: Optional[float] = None

        self.model = None
        self.predictions_df: Optional[pd.DataFrame] = None
        self.coefficients_df: Optional[pd.DataFrame] = None
        self.regularization_cv_df: Optional[pd.DataFrame] = None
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
        if self.model_type == "logistic":
            return "classification"
        if self.model_type in {"ridge", "lasso", "elasticnet"}:
            return "regression"

        task_clean = task_type.lower()
        if task_clean in {"regression", "classification"}:
            return task_clean
        if task_clean != "auto":
            raise ValueError(f"未知的 task_type: '{task_type}'")

        target_series = self.splits_raw["train"][self.target_col]
        if not pd.api.types.is_numeric_dtype(target_series):
            return "classification"
        n_unique = target_series.nunique(dropna=True)
        if n_unique <= 10:
            non_na = target_series.dropna().values
            if len(non_na) > 0 and np.all(np.mod(non_na, 1) == 0):
                return "classification"
        return "regression"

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
                f"检测到强偏态特征 (|skew|>1.0): {skew_map}。",
                "可考虑在 coding/preprocessing/04_transforms_and_scaling 中做正态化处理。",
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
                "建议使用 coding/preprocessing/03_missing_and_outliers.winsorize_iqr 进行缩尾处理。",
            )

        if not self.standardize and len(active_cols) >= 2 and self.model_type != "dummy":
            stds = train_df[active_cols].std().replace(0, np.nan).dropna()
            if not stds.empty and stds.min() > 0 and (stds.max() / stds.min()) > 100.0:
                _advise(
                    "UNSCALED_REGULARIZATION",
                    f"特征量纲悬殊 (max/min = {stds.max() / stds.min():.1f}x) 且当前关闭了 standardize。",
                    "正则化模型与逻辑回归受特征尺度影响极大，建议开启 standardize=True。",
                )

        if self.task_type == "classification":
            vc = train_df[self.target_col].value_counts(normalize=True)
            if not vc.empty and vc.min() < 0.10:
                _advise(
                    "CLASS_IMBALANCE",
                    f"分类目标存在不平衡，最小类别占比仅 {vc.min() * 100:.1f}%。",
                    "逻辑回归可考虑设置 class_weight='balanced'，下游评估关注 ROC-AUC / F1。",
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

    def _fit_target_transform(self, y_train: np.ndarray) -> np.ndarray:
        arr = np.asarray(y_train, dtype=float)
        self.target_shift_ = 0.0
        self.boxcox_lambda_ = None
        if self.target_transform is None:
            return arr.copy()
        if self.target_transform == "log":
            min_v = float(np.min(arr))
            if min_v <= 0:
                self.target_shift_ = abs(min_v) + 1.0
            return np.log(arr + self.target_shift_)
        if self.target_transform == "boxcox":
            min_v = float(np.min(arr))
            if min_v <= 0:
                self.target_shift_ = abs(min_v) + 1.0
            y_trans, lmbda = stats.boxcox(arr + self.target_shift_)
            self.boxcox_lambda_ = float(lmbda)
            return y_trans
        if self.target_transform == "sqrt":
            min_v = float(np.min(arr))
            if min_v < 0:
                self.target_shift_ = abs(min_v)
            return np.sqrt(arr + self.target_shift_)
        return arr.copy()

    def _inverse_target_transform(self, y_trans: np.ndarray) -> np.ndarray:
        arr = np.asarray(y_trans, dtype=float)
        if self.target_transform is None:
            return arr.copy()
        if self.target_transform == "log":
            return np.exp(arr) - self.target_shift_
        if self.target_transform == "boxcox":
            return inv_boxcox(arr, self.boxcox_lambda_) - self.target_shift_
        if self.target_transform == "sqrt":
            return np.square(arr) - self.target_shift_
        return arr.copy()

    def _build_estimator(self, param_val: Optional[float] = None):
        if self.model_type == "logistic":
            c_val = float(param_val if param_val is not None else self.C)
            solver = "saga" if self.l1_ratio > 0 else "lbfgs"
            return LogisticRegression(
                C=c_val,
                l1_ratio=self.l1_ratio,
                solver=solver,
                class_weight=self.class_weight,
                max_iter=self.max_iter,
                random_state=self.random_state,
            )
        if self.model_type == "ridge":
            a_val = float(param_val if param_val is not None else self.alpha)
            return Ridge(alpha=a_val, random_state=self.random_state)
        if self.model_type == "lasso":
            a_val = float(param_val if param_val is not None else self.alpha)
            return Lasso(alpha=a_val, max_iter=self.max_iter, random_state=self.random_state)
        if self.model_type == "elasticnet":
            a_val = float(param_val if param_val is not None else self.alpha)
            return ElasticNet(alpha=a_val, l1_ratio=self.l1_ratio, max_iter=self.max_iter, random_state=self.random_state)
        if self.model_type == "dummy":
            if self.task_type == "classification":
                return DummyClassifier(strategy=self.dummy_strategy or "prior", random_state=self.random_state)
            return DummyRegressor(strategy=self.dummy_strategy or "mean")
        raise ValueError(f"未知模型: {self.model_type}")

    def _get_cv_splitter(self, y_train: np.ndarray):
        if self.cv is None or self.cv < 2:
            return None
        eff_cv = min(self.cv, len(y_train))
        if eff_cv < 2:
            return None
        if self.task_type == "classification":
            counts = pd.Series(y_train).value_counts()
            if (counts >= eff_cv).all() and len(counts) > 1:
                return StratifiedKFold(n_splits=eff_cv, shuffle=True, random_state=self.random_state)
        return KFold(n_splits=eff_cv, shuffle=True, random_state=self.random_state)

    def _tune_regularization(self, X_tr: np.ndarray, y_tr: np.ndarray) -> Optional[float]:
        """在训练集交叉验证网格上寻优惩罚强度 C 或 alpha，并记录完整寻优轨迹。"""
        if self.model_type == "dummy" or not self.auto_tune:
            self.regularization_cv_df = None
            if self.model_type == "logistic":
                self.best_param_name_, self.best_param_value_ = "C", float(self.C)
            elif self.model_type in {"ridge", "lasso", "elasticnet"}:
                self.best_param_name_, self.best_param_value_ = "alpha", float(self.alpha)
            return self.best_param_value_

        splitter = self._get_cv_splitter(y_tr)
        if splitter is None:
            self.regularization_cv_df = None
            val = float(self.C if self.model_type == "logistic" else self.alpha)
            self.best_param_name_ = "C" if self.model_type == "logistic" else "alpha"
            self.best_param_value_ = val
            return val

        grid = np.logspace(-3, 3, 13)
        param_name = "C" if self.model_type == "logistic" else "alpha"
        scoring = "neg_log_loss" if self.model_type == "logistic" else "neg_root_mean_squared_error"

        rows = []
        for val in grid:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    est = self._build_estimator(param_val=float(val))
                    scores = cross_val_score(est, X_tr, y_tr, cv=splitter, scoring=scoring)
                rows.append({
                    "param_name": param_name,
                    "param_value": float(val),
                    "cv_scoring": scoring,
                    "cv_mean_score": float(np.mean(scores)),
                    "cv_std_score": float(np.std(scores)),
                })
            except Exception:
                continue

        if not rows:
            self.regularization_cv_df = None
            fallback = float(self.C if self.model_type == "logistic" else self.alpha)
            self.best_param_name_, self.best_param_value_ = param_name, fallback
            return fallback

        cv_df = pd.DataFrame(rows)
        best_idx = int(cv_df["cv_mean_score"].idxmax())
        cv_df["is_selected"] = False
        cv_df.loc[best_idx, "is_selected"] = True
        self.regularization_cv_df = cv_df

        best_val = float(cv_df.loc[best_idx, "param_value"])
        self.best_param_name_, self.best_param_value_ = param_name, best_val
        return best_val

    def _compute_logit_pvalues(self, X_tr: np.ndarray, y_tr: np.ndarray) -> Optional[Dict[str, Tuple[float, float]]]:
        """二分类 logistic 时可选尝试无正则 statsmodels.Logit，补充统计显著性参考。"""
        if not self.compute_logit_pvalues or self.model_type != "logistic" or len(self.classes_) != 2:
            return None
        if len(y_tr) <= len(self.feature_cols) + 2:
            return None
        try:
            y_bin = (y_tr == self.classes_[1]).astype(int)
            X_const = sm.add_constant(X_tr, has_constant="add")
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                res = sm.Logit(y_bin, X_const).fit(disp=False, maxiter=200)
            out: Dict[str, Tuple[float, float]] = {}
            out["intercept"] = (float(res.bse[0]), float(res.pvalues[0]))
            for i, feat in enumerate(self.feature_cols):
                out[feat] = (float(res.bse[i + 1]), float(res.pvalues[i + 1]))
            return out
        except Exception:
            return None

    def _extract_coefficients(self, logit_stats: Optional[Dict[str, Tuple[float, float]]]) -> Optional[pd.DataFrame]:
        if self.model_type == "dummy":
            return None

        scales = self.scaler_.scale_ if self.scaler_ is not None else np.ones(len(self.feature_cols), dtype=float)
        means = self.scaler_.mean_ if self.scaler_ is not None else np.zeros(len(self.feature_cols), dtype=float)
        safe_scales = np.where(scales == 0, 1.0, scales)

        coefs = np.asarray(self.model.coef_, dtype=float)
        intercepts = np.atleast_1d(np.asarray(self.model.intercept_, dtype=float))

        rows = []
        if self.model_type == "logistic":
            if coefs.ndim == 1:
                coefs = coefs.reshape(1, -1)
            labels = [str(self.classes_[1])] if len(self.classes_) == 2 else [str(c) for c in self.classes_]
            for r_idx, cls_label in enumerate(labels):
                c_vec = coefs[r_idx]
                c_orig = c_vec / safe_scales
                b0_scaled = float(intercepts[r_idx])
                b0_orig = b0_scaled - float(np.sum(c_vec * means / safe_scales))

                l_bse, l_pval = logit_stats.get("intercept", (np.nan, np.nan)) if (logit_stats and r_idx == 0) else (np.nan, np.nan)
                rows.append({
                    "class_label": cls_label,
                    "feature": "intercept",
                    "coef_model_scale": b0_scaled,
                    "coef_orig_scale": b0_orig,
                    "abs_coef_model_scale": abs(b0_scaled),
                    "odds_ratio_model_scale": float(np.exp(np.clip(b0_scaled, -50, 50))),
                    "selected": True,
                    "logit_std_err": l_bse,
                    "logit_p_value": l_pval,
                })
                for f_idx, feat in enumerate(self.feature_cols):
                    cm = float(c_vec[f_idx])
                    co = float(c_orig[f_idx])
                    f_bse, f_pval = logit_stats.get(feat, (np.nan, np.nan)) if (logit_stats and r_idx == 0) else (np.nan, np.nan)
                    rows.append({
                        "class_label": cls_label,
                        "feature": feat,
                        "coef_model_scale": cm,
                        "coef_orig_scale": co,
                        "abs_coef_model_scale": abs(cm),
                        "odds_ratio_model_scale": float(np.exp(np.clip(cm, -50, 50))),
                        "selected": abs(cm) > 1e-8,
                        "logit_std_err": f_bse,
                        "logit_p_value": f_pval,
                    })
        else:
            c_vec = coefs.ravel()
            c_orig = c_vec / safe_scales
            b0_scaled = float(intercepts[0])
            b0_orig = b0_scaled - float(np.sum(c_vec * means / safe_scales))
            rows.append({
                "class_label": "global",
                "feature": "intercept",
                "coef_model_scale": b0_scaled,
                "coef_orig_scale": b0_orig,
                "abs_coef_model_scale": abs(b0_scaled),
                "selected": True,
            })
            for f_idx, feat in enumerate(self.feature_cols):
                cm = float(c_vec[f_idx])
                co = float(c_orig[f_idx])
                rows.append({
                    "class_label": "global",
                    "feature": feat,
                    "coef_model_scale": cm,
                    "coef_orig_scale": co,
                    "abs_coef_model_scale": abs(cm),
                    "selected": abs(cm) > 1e-8,
                })
        return pd.DataFrame(rows)

    def _predict_split_frame(self, split_name: str, df: pd.DataFrame) -> pd.DataFrame:
        X_raw = df[self.feature_cols].values
        X_in = self.scaler_.transform(X_raw) if self.scaler_ is not None else X_raw

        out_dict: Dict[str, Any] = {
            "split": [split_name] * len(df),
            "sample_index": df.index.to_numpy(),
        }
        if self.id_col:
            out_dict[self.id_col] = df[self.id_col].values

        y_true = df[self.target_col].values
        if self.task_type == "regression":
            pred_trans = np.asarray(self.model.predict(X_in), dtype=float)
            pred_orig = self._inverse_target_transform(pred_trans)
            y_true_num = np.asarray(y_true, dtype=float)
            out_dict["y_true"] = y_true_num
            out_dict["y_pred"] = pred_orig
            out_dict["residual"] = y_true_num - pred_orig
            if self.target_transform is not None:
                out_dict["y_true_transformed"] = self._apply_target_transform(y_true_num)
                out_dict["y_pred_transformed"] = pred_trans
        else:
            y_pred = self.model.predict(X_in)
            out_dict["y_true"] = y_true
            out_dict["y_pred"] = y_pred
            if hasattr(self.model, "predict_proba"):
                probs = self.model.predict_proba(X_in)
                for idx, cls_label in enumerate(self.model.classes_):
                    out_dict[f"prob_{cls_label}"] = probs[:, idx]
        return pd.DataFrame(out_dict)

    def _apply_target_transform(self, y_arr: np.ndarray) -> np.ndarray:
        arr = np.asarray(y_arr, dtype=float)
        if self.target_transform is None:
            return arr.copy()
        shifted = arr + self.target_shift_
        if self.target_transform == "log":
            return np.log(shifted)
        if self.target_transform == "boxcox":
            return stats.boxcox(shifted, lmbda=self.boxcox_lambda_)
        if self.target_transform == "sqrt":
            return np.sqrt(shifted)
        return arr.copy()

    def fit(self) -> "MCMGeneralizedLinearBaseline":
        train_df = self.splits_raw["train"]
        X_train_raw = train_df[self.feature_cols].values
        y_train_raw = train_df[self.target_col].values

        if self.standardize and self.model_type != "dummy":
            self.scaler_ = StandardScaler().fit(X_train_raw)
            X_train = self.scaler_.transform(X_train_raw)
        else:
            self.scaler_ = None
            X_train = X_train_raw

        if self.task_type == "classification":
            self.classes_ = np.unique(y_train_raw)
            y_train_fit = y_train_raw
        else:
            y_train_fit = self._fit_target_transform(y_train_raw)

        best_param = self._tune_regularization(X_train, y_train_fit)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            self.model = self._build_estimator(param_val=best_param)
            self.model.fit(X_train, y_train_fit)

        logit_stats = self._compute_logit_pvalues(X_train, y_train_fit)
        self.coefficients_df = self._extract_coefficients(logit_stats)

        pred_frames = [
            self._predict_split_frame(s, self.splits_raw[s])
            for s in ("train", "val", "test")
            if s in self.splits_raw
        ]
        self.predictions_df = pd.concat(pred_frames, ignore_index=True)

        n_selected = None
        if self.coefficients_df is not None:
            feat_rows = self.coefficients_df[self.coefficients_df["feature"] != "intercept"]
            n_selected = int(feat_rows.groupby("feature")["selected"].any().sum())

        self.model_diagnostics = {
            "model_type": self.model_type,
            "task_type": self.task_type,
            "standardize": self.standardize if self.model_type != "dummy" else False,
            "best_param_name": self.best_param_name_,
            "best_param_value": self.best_param_value_,
            "l1_ratio": self.l1_ratio if self.model_type in {"elasticnet", "logistic"} else None,
            "n_features_total": len(self.feature_cols),
            "n_selected_features": n_selected,
            "classes": self.classes_.tolist() if self.classes_ is not None else None,
            "target_transform": self.target_transform,
            "target_shift": float(self.target_shift_),
            "boxcox_lambda": self.boxcox_lambda_,
            "logit_pvalues_computed": logit_stats is not None,
        }
        return self

    def predict(self, data: Union[str, Path, pd.DataFrame]) -> pd.DataFrame:
        if self.model is None:
            raise RuntimeError("模型尚未训练，请先调用 fit() 或 run()。")
        df_new, _ = self._load_dataset(data, "predict_input")
        missing = [c for c in self.feature_cols if c not in df_new.columns]
        if missing:
            raise KeyError(f"预测输入缺少特征列: {missing}")

        X_new_raw = df_new[self.feature_cols].values
        X_new = self.scaler_.transform(X_new_raw) if self.scaler_ is not None else X_new_raw

        if self.task_type == "regression":
            pred_trans = np.asarray(self.model.predict(X_new), dtype=float)
            pred_orig = self._inverse_target_transform(pred_trans)
            out = pd.DataFrame({"y_pred": pred_orig})
        else:
            y_pred = self.model.predict(X_new)
            out = pd.DataFrame({"y_pred": y_pred})
            if hasattr(self.model, "predict_proba"):
                probs = self.model.predict_proba(X_new)
                for idx, cls_label in enumerate(self.model.classes_):
                    out[f"prob_{cls_label}"] = probs[:, idx]

        if self.id_col and self.id_col in df_new.columns:
            out.insert(0, self.id_col, df_new[self.id_col].values)
        return out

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
            f"# 广义/正则化线性模型 Baseline 运行记录 ({self.model_type.upper()} / {self.task_type} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **目标列**：`{self.target_col}` | **任务类型**：`{self.task_type}` | **特征数**：`{len(self.feature_cols)}`",
            f"- **最佳正则参数**：`{diag.get('best_param_name')} = {diag.get('best_param_value')}` | **保留非零特征数**：`{diag.get('n_selected_features')}`",
            "",
            "## 1. 数据集输入与目标分布摘要（无副本留存）",
            "",
        ]
        for s_name, cnt in prof["splits_row_count"].items():
            src = prof["input_sources"].get(s_name) or "In-Memory DataFrame"
            ts = prof["target_summary"].get(s_name, {})
            lines.append(f"- **`{s_name}`**（{cnt} 行，`{src}`）：`{ts}`")

        lines.extend(["", "## 2. 输入审查提示", ""])
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部输入审查通过，无异常提示。")

        if self.coefficients_df is not None and not self.coefficients_df.empty:
            feat_df = self.coefficients_df[self.coefficients_df["feature"] != "intercept"].sort_values(
                by="abs_coef_model_scale", ascending=False
            ).head(8)
            lines.extend([
                "",
                "## 3. 系数影响排序预览（Top 8，按模型尺度绝对值）",
                "",
                "| Class | Feature | Coef (Model) | Coef (Orig) | Selected |",
                "| :--- | :--- | ---: | ---: | :---: |",
            ])
            for _, r in feat_df.iterrows():
                lines.append(
                    f"| `{r['class_label']}` | `{r['feature']}` | {r['coef_model_scale']:.4f} | {r['coef_orig_scale']:.4f} | {bool(r['selected'])} |"
                )

        lines.extend(["", "## 4. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMGeneralizedLinearBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMGeneralizedLinearBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMGeneralizedLinearBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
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
        if self.coefficients_df is not None:
            coef_path = analysis_dir / "coefficients.csv"
            self.coefficients_df.to_csv(coef_path, index=False, encoding="utf-8")
            paths["coefficients"] = str(coef_path)
        if self.regularization_cv_df is not None:
            cv_path = analysis_dir / "regularization_cv.csv"
            self.regularization_cv_df.to_csv(cv_path, index=False, encoding="utf-8")
            paths["regularization_cv"] = str(cv_path)
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "generalized_and_regularized_linear",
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
            "model_config": {
                "standardize": self.standardize,
                "auto_tune": self.auto_tune,
                "alpha": self.alpha,
                "C": self.C,
                "l1_ratio": self.l1_ratio,
                "cv": self.cv,
                "class_weight": self.class_weight,
                "target_transform": self.target_transform,
            },
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "evaluation": "读取 predictions.csv 按 split 分组计算分类 (Accuracy/F1/ROC-AUC) 或回归 (RMSE/MAE/R2) 指标，并与 dummy 对照",
                "error_slicing": "通过 sample_index 或 id_col 关联原 CSV 定位误分类/高残差样本",
                "model_interpretation": "读取 analysis/coefficients.csv (odds_ratio/selected) 与 analysis/regularization_cv.csv 解释特征方向与正则选择依据",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMGeneralizedLinearBaseline":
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
    TARGET_COL = "Risk_Label"
    ID_COL = "sample_id"
    SELECTED_MODEL = "logistic"  # 可选: 'logistic', 'ridge', 'lasso', 'elasticnet', 'dummy'

    if TRAIN_PATH is None:
        rng = np.random.default_rng(42)
        n = 240
        x1 = rng.normal(0, 1, n)
        x2 = 0.85 * x1 + rng.normal(0, 0.3, n)  # 强共线特征
        x3 = rng.normal(0, 1, n)
        logits = 1.4 * x1 - 1.1 * x3 + 0.3
        probs = 1.0 / (1.0 + np.exp(-logits))
        y_cls = (rng.random(n) < probs).astype(int)
        y_reg = 3.0 * x1 + 0.2 * x2 - 2.0 * x3 + rng.normal(0, 0.6, n)

        df_cls = pd.DataFrame({ID_COL: np.arange(1, n + 1), "X1": x1, "X2": x2, "X3": x3, TARGET_COL: y_cls})
        df_reg = pd.DataFrame({ID_COL: np.arange(1, n + 1), "X1": x1, "X2": x2, "X3": x3, "Score": y_reg})

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            df_cls.iloc[:160].to_csv(tmp_path / "cls_train.csv", index=False)
            df_cls.iloc[160:200].to_csv(tmp_path / "cls_val.csv", index=False)
            df_cls.iloc[200:].to_csv(tmp_path / "cls_test.csv", index=False)

            r_log = MCMGeneralizedLinearBaseline(
                train_data=tmp_path / "cls_train.csv",
                val_data=tmp_path / "cls_val.csv",
                test_data=tmp_path / "cls_test.csv",
                target_col=TARGET_COL,
                id_col=ID_COL,
                model_type="logistic",
                output_dir=tmp_path / "outputs",
            ).run()
            print("[✓] logistic 演示产出：", r_log.saved_paths)
            print(r_log.coefficients_df.round(4).to_string(index=False))

            r_las = MCMGeneralizedLinearBaseline(
                train_data=df_reg.iloc[:160],
                val_data=df_reg.iloc[160:200],
                test_data=df_reg.iloc[200:],
                target_col="Score",
                id_col=ID_COL,
                model_type="lasso",
                output_dir=tmp_path / "outputs",
            ).run()
            print("\n[✓] lasso 演示产出：", r_las.saved_paths)
            print(r_las.coefficients_df.round(4).to_string(index=False))
    else:
        runner = MCMGeneralizedLinearBaseline(
            train_data=TRAIN_PATH,
            val_data=VAL_PATH,
            test_data=TEST_PATH,
            target_col=TARGET_COL,
            id_col=ID_COL,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/generalized_linear",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
