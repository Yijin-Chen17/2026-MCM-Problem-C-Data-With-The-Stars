"""
MCM/ICM Baseline Series: 01 - Linear Regression (纯数据处理与建模产出)

核心职责（已剥离绘图、LaTeX 与通用评估，独立单文件无外部 utils 依赖）：
1. 接收预先划分并预处理好的训练集、验证集（可选）与测试集（可选），内置支持 CSV 文件路径或 DataFrame；
2. 执行输入数据审查（阻断缺失/无穷/非数值/ID泄露等异常；对偏态/离群/量纲悬殊等给出调用 coding/preprocessing/ 的提示）；
3. 支持可选的无泄露回归公式扩展（缩放/对数/中心化二次项/交互项）；
4. 【特别保留】内置 `target_transform`（None / 'log' / 'boxcox' / 'sqrt'）：
   - 与上游纯特征预处理不同，因变量变换直接决定模型输出尺度；
   - 本模块仅在训练集拟合平移量 shift 与 Box-Cox lambda（杜绝泄露），并在预测与置信/预测区间计算后自动执行精确逆变换，
     保证输出的 `y_pred`、`ci_lower/upper`、`pi_lower/upper` 严格回到原始物理量纲；
5. 根据所选 `model_type`（'ols' 或 'rlm'）完成单模型拟合，导出标准预测表与系数/VIF/LINE 诊断数据至指定目录。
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
from sklearn.preprocessing import MinMaxScaler, RobustScaler, StandardScaler
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor
from statsmodels.stats.stattools import durbin_watson


class _CenteringScaler:
    """仅做均值中心化（用于消除高阶项共线性，同时保留原尺度斜率单位）。"""

    def __init__(self):
        self.mean_: Optional[np.ndarray] = None

    def fit(self, X: np.ndarray) -> "_CenteringScaler":
        self.mean_ = np.mean(X, axis=0)
        return self

    def transform(self, X: np.ndarray) -> np.ndarray:
        return X - self.mean_

    def fit_transform(self, X: np.ndarray) -> np.ndarray:
        return self.fit(X).transform(X)


class MCMRegressionBaseline:
    """
    线性回归基准模型流水线（CSV/DataFrame 输入 + 单模型选择 + 预测数据与内生统计产物导出）
    """

    MODEL_FAMILIES = {"ols", "rlm"}
    TARGET_TRANSFORMS = {None, "log", "boxcox", "sqrt"}
    FEATURE_SCALINGS = {None, "zscore", "minmax", "robust", "centering"}

    def __init__(
        self,
        train_data: Union[str, Path, pd.DataFrame],
        target_col: str,
        val_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        test_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        feature_cols: Optional[List[str]] = None,
        id_col: Optional[str] = None,
        exclude_cols: Optional[List[str]] = None,
        model_type: str = "ols",
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        # --- 可选模型公式与量纲还原配置 ---
        feature_scaling: Optional[str] = None,     # None, 'zscore', 'minmax', 'robust', 'centering'
        target_transform: Optional[str] = None,    # None, 'log', 'boxcox', 'sqrt'（输出时自动逆变换回原物理单位）
        log_features: Optional[List[str]] = None,
        add_polynomial: bool = False,
        add_interactions: bool = False,
        drop_constant_features: bool = True,
        alpha: float = 0.05,
    ):
        """
        初始化线性回归基准模型。

        :param train_data: 训练集 CSV 路径或 DataFrame
        :param target_col: 目标变量列名
        :param val_data: 验证集 CSV 路径或 DataFrame（可选）
        :param test_data: 测试集 CSV 路径或 DataFrame（可选）
        :param feature_cols: 自变量特征列；为 None 时自动选取除目标列与排除列外的全部列
        :param id_col: 样本标识列（训练时自动剔除，保存预测结果时原样带回）
        :param exclude_cols: 额外需要排除的列名列表
        :param model_type: 'ols' (普通最小二乘) 或 'rlm' (Huber 稳健回归)
        :param output_dir: 输出根目录；保存时将写入 <output_dir>/<run_name>/
        :param run_name: 子文件夹名称，默认与 model_type 相同
        :param feature_scaling: 可选特征缩放模式（仅在训练集 fit）
        :param target_transform: 可选目标变量变换模式（仅在训练集拟合变换参数，预测后自动精确逆变换还原物理量纲）
        :param log_features: 指定取对数的特征列名
        :param add_polynomial: 是否增加中心化二次项
        :param add_interactions: 是否增加中心化两两交互项
        :param drop_constant_features: 审查发现零方差常量列时是否自动剔除
        :param alpha: 系数置信区间与预测区间的显著性水平（默认 0.05 对应 95% 区间）
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，可选为: {sorted(self.MODEL_FAMILIES)}")
        if target_transform not in self.TARGET_TRANSFORMS:
            raise ValueError(f"未知的 target_transform: '{target_transform}'，可选为: {self.TARGET_TRANSFORMS}")
        if feature_scaling not in self.FEATURE_SCALINGS:
            raise ValueError(f"未知的 feature_scaling: '{feature_scaling}'，可选为: {self.FEATURE_SCALINGS}")

        self.model_type = model_clean
        self.target_col = target_col
        self.id_col = id_col
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.feature_scaling = feature_scaling
        self.target_transform = target_transform
        self.log_features = list(log_features) if log_features else []
        self.add_polynomial = add_polynomial
        self.add_interactions = add_interactions
        self.drop_constant_features = drop_constant_features
        self.alpha = alpha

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

        # 2. 解析特征列并执行输入审查
        excludes = list(exclude_cols) if exclude_cols else []
        if id_col:
            excludes.append(id_col)
        self.feature_cols = self._resolve_feature_columns(
            self.splits_raw["train"],
            target_col=self.target_col,
            feature_cols=feature_cols,
            exclude_cols=excludes,
        )
        self.audit_report = self._audit_inputs()

        const_cols = self.audit_report.get("constant_features", [])
        if const_cols and self.drop_constant_features:
            self.feature_cols = [c for c in self.feature_cols if c not in const_cols]
            if not self.feature_cols:
                raise ValueError("剔除零方差常量列后已无可用特征。")

        # 3. 训练集拟合的变换状态（严禁使用 val/test 统计量）
        self.log_shifts_: Dict[str, float] = {}
        self.base_cols_: List[str] = []
        self.center_means_: Optional[pd.Series] = None
        self.scaler_ = None
        self.final_feature_names: List[str] = []

        self.target_shift_: float = 0.0
        self.boxcox_lambda_: Optional[float] = None

        # 4. 运行时状态与产出属性
        self.X_splits: Dict[str, pd.DataFrame] = {}
        self.y_trans_splits: Dict[str, np.ndarray] = {}
        self.y_orig_splits: Dict[str, np.ndarray] = {}

        self.model = None
        self.std_model = None
        self.predictions_df: Optional[pd.DataFrame] = None
        self.coefficients_df: Optional[pd.DataFrame] = None
        self.vif_df: Optional[pd.DataFrame] = None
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

    def _audit_inputs(self) -> Dict[str, Any]:
        """输入数据审查：阻断致命异常，并对偏态/离群/量纲问题提示调用 coding/preprocessing/。"""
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
            non_num = [c for c in required if not pd.api.types.is_numeric_dtype(df[c])]
            if non_num:
                raise TypeError(
                    f"[审查拦截] '{split_name}' 存在非数值列: {non_num}。"
                    f"请先调用 coding/preprocessing/02_strings_and_categorical 完成编码。"
                )
            nan_cols = {k: int(v) for k, v in df[required].isna().sum().items() if v > 0}
            if nan_cols:
                raise ValueError(
                    f"[审查拦截] '{split_name}' 存在未处理缺失值 (NaN): {nan_cols}。"
                    f"请先调用 coding/preprocessing/03_missing_and_outliers 完成插补。"
                )
            inf_cols = {c: int(np.isinf(df[c].values).sum()) for c in required if np.isinf(df[c].values).any()}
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
                "建议使用 coding/preprocessing/01_eda_and_audit.detect_constant_columns 排查，当前将按配置处理。",
            )

        active_cols = [c for c in self.feature_cols if c not in const_cols]
        skew_map = {c: round(float(train_df[c].skew()), 3) for c in active_cols if abs(float(train_df[c].skew())) > 1.0}
        if skew_map:
            report["skewed_features"] = skew_map
            _advise(
                "HIGH_SKEWNESS",
                f"检测到强偏态特征 (|skew|>1.0): {skew_map}。",
                "可在上游使用 coding/preprocessing/04_transforms_and_scaling 或启用 log_features。",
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
                "可使用 coding/preprocessing/03_missing_and_outliers.winsorize_iqr 缩尾，或改选 model_type='rlm'。",
            )

        if len(active_cols) >= 2:
            stds = train_df[active_cols].std().replace(0, np.nan).dropna()
            if not stds.empty and stds.min() > 0 and (stds.max() / stds.min()) > 100.0:
                _advise(
                    "SCALE_DISPARITY",
                    f"特征标准差量纲悬殊 (max/min = {stds.max() / stds.min():.1f}x)。",
                    "建议在上游完成标准化，或启用 feature_scaling='zscore'。",
                )

        if active_cols and n_train < 5 * len(active_cols):
            _advise(
                "LOW_SAMPLE_FEATURE_RATIO",
                f"训练样本数 ({n_train}) 低于特征数 ({len(active_cols)}) 的 5 倍。",
                "注意过拟合与共线性风险，慎用 add_polynomial / add_interactions。",
            )

        y_skew = float(train_df[self.target_col].skew())
        if abs(y_skew) > 1.0:
            report["target_skewness"] = round(y_skew, 3)
            _advise(
                "TARGET_SKEWNESS",
                f"目标变量 '{self.target_col}' 偏度为 {y_skew:.3f} (|skew|>1.0)。",
                "可开启模型内置 target_transform='log' 或 'boxcox'（预测后会自动逆变换还原物理量纲）。",
            )

        return report

    def _fit_target_transform(self, y_train: np.ndarray) -> np.ndarray:
        """仅在训练集拟合目标变量变换参数（shift 与 Box-Cox lambda），避免任何数据泄露。"""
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

    def _apply_target_transform(self, y_arr: np.ndarray) -> np.ndarray:
        arr = np.asarray(y_arr, dtype=float)
        if self.target_transform is None:
            return arr.copy()
        shifted = arr + self.target_shift_
        if self.target_transform == "log":
            if np.any(shifted <= 0):
                raise ValueError("目标变量出现比训练集更小的非正值，无法应用已拟合的对数变换。")
            return np.log(shifted)
        if self.target_transform == "boxcox":
            if np.any(shifted <= 0):
                raise ValueError("目标变量出现 <= 0 的值，无法应用已拟合的 Box-Cox 变换。")
            return stats.boxcox(shifted, lmbda=self.boxcox_lambda_)
        if self.target_transform == "sqrt":
            if np.any(shifted < 0):
                raise ValueError("目标变量出现 < 0 的值，无法应用已拟合的平方根变换。")
            return np.sqrt(shifted)
        return arr.copy()

    def _inverse_target_transform(self, y_trans: np.ndarray) -> np.ndarray:
        """精确逆变换还原为原始物理量纲（包含平移量 target_shift_ 的扣减）。"""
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

    def _build_features(self, X_df: pd.DataFrame, is_train: bool) -> pd.DataFrame:
        """无泄露构造可选对数/高阶/缩放特征矩阵（中心化均值与缩放器仅在训练集拟合）。"""
        X_mat = X_df.copy()
        for col in self.log_features:
            if col in X_mat.columns:
                if is_train:
                    min_v = float(X_mat[col].min())
                    self.log_shifts_[col] = abs(min_v) + 1.0 if min_v <= 0 else 0.0
                shifted = X_mat[col] + self.log_shifts_.get(col, 0.0)
                if (shifted <= 0).any():
                    raise ValueError(f"对数特征 '{col}' 存在 <= 0 的值。")
                X_mat[f"log_{col}"] = np.log(shifted)
                X_mat.drop(columns=[col], inplace=True)

        if is_train:
            self.base_cols_ = list(X_mat.columns)
            self.center_means_ = X_mat[self.base_cols_].mean()

        X_centered = X_mat[self.base_cols_] - self.center_means_
        if self.add_polynomial:
            for col in self.base_cols_:
                X_mat[f"{col}_sq"] = X_centered[col] ** 2
        if self.add_interactions:
            for i in range(len(self.base_cols_)):
                for j in range(i + 1, len(self.base_cols_)):
                    c1, c2 = self.base_cols_[i], self.base_cols_[j]
                    X_mat[f"{c1}x{c2}"] = X_centered[c1] * X_centered[c2]

        if is_train:
            self.final_feature_names = list(X_mat.columns)
            if self.feature_scaling == "zscore":
                self.scaler_ = StandardScaler().fit(X_mat.values)
            elif self.feature_scaling == "minmax":
                self.scaler_ = MinMaxScaler().fit(X_mat.values)
            elif self.feature_scaling == "robust":
                self.scaler_ = RobustScaler().fit(X_mat.values)
            elif self.feature_scaling == "centering":
                self.scaler_ = _CenteringScaler().fit(X_mat.values)
            else:
                self.scaler_ = None

        X_mat = X_mat[self.final_feature_names]
        if self.scaler_ is not None:
            return pd.DataFrame(self.scaler_.transform(X_mat.values), columns=self.final_feature_names, index=X_df.index)
        return X_mat

    def _fit_core_model(self, y_arr: np.ndarray, X_const: pd.DataFrame):
        if self.model_type == "ols":
            return sm.OLS(y_arr, X_const).fit()
        return sm.RLM(y_arr, X_const, M=sm.robust.norms.HuberT()).fit()

    def _predict_split_frame(self, split_name: str) -> pd.DataFrame:
        X_df = self.X_splits[split_name]
        y_orig = self.y_orig_splits[split_name]
        y_trans = self.y_trans_splits[split_name]
        X_const = sm.add_constant(X_df, has_constant="add")

        out_dict: Dict[str, Any] = {
            "split": [split_name] * len(y_orig),
            "sample_index": self.splits_raw[split_name].index.to_numpy(),
        }
        if self.id_col:
            out_dict[self.id_col] = self.splits_raw[split_name][self.id_col].values

        if self.model_type == "ols" and hasattr(self.model, "get_prediction"):
            pred_summary = self.model.get_prediction(X_const).summary_frame(alpha=self.alpha)
            pred_trans = pred_summary["mean"].values
            pred_orig = self._inverse_target_transform(pred_trans)
            out_dict["y_true"] = y_orig
            out_dict["y_pred"] = pred_orig
            out_dict["residual"] = y_orig - pred_orig
            out_dict["ci_lower"] = self._inverse_target_transform(pred_summary["mean_ci_lower"].values)
            out_dict["ci_upper"] = self._inverse_target_transform(pred_summary["mean_ci_upper"].values)
            out_dict["pi_lower"] = self._inverse_target_transform(pred_summary["obs_ci_lower"].values)
            out_dict["pi_upper"] = self._inverse_target_transform(pred_summary["obs_ci_upper"].values)
        else:
            pred_trans = np.asarray(self.model.predict(X_const))
            pred_orig = self._inverse_target_transform(pred_trans)
            out_dict["y_true"] = y_orig
            out_dict["y_pred"] = pred_orig
            out_dict["residual"] = y_orig - pred_orig

        if self.target_transform is not None:
            out_dict["y_true_transformed"] = y_trans
            out_dict["y_pred_transformed"] = pred_trans

        return pd.DataFrame(out_dict)

    def _extract_coefficients(self) -> pd.DataFrame:
        params = self.model.params
        bse = self.model.bse
        tvalues = self.model.tvalues
        pvalues = self.model.pvalues
        ci = np.asarray(self.model.conf_int(alpha=self.alpha))

        std_params = np.asarray(self.std_model.params)
        std_beta_map = {name: float(std_params[idx + 1]) for idx, name in enumerate(self.final_feature_names)}

        rows = []
        for idx, name in enumerate(params.index):
            p_val = float(pvalues.iloc[idx] if hasattr(pvalues, "iloc") else pvalues[idx])
            sb = std_beta_map.get(name, np.nan)
            sig = "***" if p_val < 0.001 else ("**" if p_val < 0.01 else ("*" if p_val < 0.05 else ""))
            rows.append({
                "feature": name,
                "coef": float(params.iloc[idx] if hasattr(params, "iloc") else params[idx]),
                "std_err": float(bse.iloc[idx] if hasattr(bse, "iloc") else bse[idx]),
                "t_stat": float(tvalues.iloc[idx] if hasattr(tvalues, "iloc") else tvalues[idx]),
                "p_value": p_val,
                "significance": sig,
                "ci_lower": float(ci[idx, 0]),
                "ci_upper": float(ci[idx, 1]),
                "std_beta": sb,
                "abs_std_beta": abs(sb) if not np.isnan(sb) else np.nan,
            })
        return pd.DataFrame(rows)

    def _compute_vif(self, X_train: pd.DataFrame) -> pd.DataFrame:
        if len(self.final_feature_names) < 2:
            return pd.DataFrame({"feature": self.final_feature_names, "vif": [1.0] * len(self.final_feature_names)})

        X_with_const = sm.add_constant(X_train, has_constant="add").values
        rows = []
        for i, feat in enumerate(self.final_feature_names):
            try:
                vif_val = float(variance_inflation_factor(X_with_const, i + 1))
            except Exception:
                vif_val = float("inf")
            rows.append({"feature": feat, "vif": vif_val})
        return pd.DataFrame(rows).sort_values(by="vif", ascending=False).reset_index(drop=True)

    def _extract_diagnostics(self, X_train: pd.DataFrame) -> Dict[str, Any]:
        residuals = np.asarray(self.model.resid)
        dw = float(durbin_watson(residuals))
        X_const = sm.add_constant(X_train, has_constant="add").values
        bp_stat, bp_pval, _, _ = het_breuschpagan(residuals, X_const)
        jb_stat, jb_pval = stats.jarque_bera(residuals)
        max_vif = float(self.vif_df["vif"].max()) if self.vif_df is not None and not self.vif_df.empty else np.nan

        diag: Dict[str, Any] = {
            "model_type": self.model_type,
            "n_train": int(len(X_train)),
            "n_features": int(len(self.final_feature_names)),
            "durbin_watson": round(dw, 6),
            "breusch_pagan_stat": round(float(bp_stat), 6),
            "breusch_pagan_pvalue": round(float(bp_pval), 6),
            "jarque_bera_stat": round(float(jb_stat), 6),
            "jarque_bera_pvalue": round(float(jb_pval), 6),
            "max_vif": round(max_vif, 6) if np.isfinite(max_vif) else None,
            "target_transform": self.target_transform,
            "target_shift": float(self.target_shift_),
            "boxcox_lambda": self.boxcox_lambda_,
            "log_shifts": dict(self.log_shifts_),
        }
        if hasattr(self.model, "rsquared"):
            diag["r2_train_model_scale"] = round(float(self.model.rsquared), 6)
            diag["adj_r2_train_model_scale"] = round(float(self.model.rsquared_adj), 6)
        if hasattr(self.model, "fvalue"):
            diag["f_statistic"] = round(float(self.model.fvalue), 6)
            diag["f_pvalue"] = float(self.model.f_pvalue)
        if hasattr(self.model, "aic"):
            diag["aic"] = round(float(self.model.aic), 6)
            diag["bic"] = round(float(self.model.bic), 6)
        return diag

    def fit(self) -> "MCMRegressionBaseline":
        """执行拟合、各划分预测输出以及系数/VIF/LINE 内生分析数据提取。"""
        X_train_raw = self.splits_raw["train"][self.feature_cols]
        y_train_raw = self.splits_raw["train"][self.target_col].values

        self.X_splits["train"] = self._build_features(X_train_raw, is_train=True)
        self.y_orig_splits["train"] = y_train_raw
        self.y_trans_splits["train"] = self._fit_target_transform(y_train_raw)

        for split_name in ("val", "test"):
            if split_name in self.splits_raw:
                X_s = self.splits_raw[split_name][self.feature_cols]
                y_s = self.splits_raw[split_name][self.target_col].values
                self.X_splits[split_name] = self._build_features(X_s, is_train=False)
                self.y_orig_splits[split_name] = y_s
                self.y_trans_splits[split_name] = self._apply_target_transform(y_s)

        X_train_const = sm.add_constant(self.X_splits["train"], has_constant="add")
        self.model = self._fit_core_model(self.y_trans_splits["train"], X_train_const)

        X_std = (self.X_splits["train"] - self.X_splits["train"].mean()) / self.X_splits["train"].std(ddof=0).replace(0, 1.0)
        y_tr = self.y_trans_splits["train"]
        y_scale = float(np.std(y_tr))
        y_std = (y_tr - np.mean(y_tr)) / (y_scale if y_scale > 0 else 1.0)
        self.std_model = self._fit_core_model(y_std, sm.add_constant(X_std.values, has_constant="add"))

        pred_frames = [
            self._predict_split_frame(s)
            for s in ("train", "val", "test")
            if s in self.X_splits
        ]
        self.predictions_df = pd.concat(pred_frames, ignore_index=True)
        self.coefficients_df = self._extract_coefficients()
        self.vif_df = self._compute_vif(self.X_splits["train"])
        self.model_diagnostics = self._extract_diagnostics(self.X_splits["train"])
        return self

    def predict(self, data: Union[str, Path, pd.DataFrame]) -> pd.DataFrame:
        """对未见数据（CSV 路径或 DataFrame）执行预测并自动逆变换回原物理量纲。"""
        if self.model is None:
            raise RuntimeError("模型尚未训练，请先调用 fit() 或 run()。")

        df_new, _ = self._load_dataset(data, "predict_input")
        X_new = self._build_features(df_new[self.feature_cols], is_train=False)
        X_new_const = sm.add_constant(X_new, has_constant="add")

        pred_trans = np.asarray(self.model.predict(X_new_const))
        pred_orig = self._inverse_target_transform(pred_trans)

        out = pd.DataFrame({"y_pred": pred_orig})
        if self.id_col and self.id_col in df_new.columns:
            out.insert(0, self.id_col, df_new[self.id_col].values)
        if self.target_transform is not None:
            out["y_pred_transformed"] = pred_trans
        return out

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMRegressionBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMRegressionBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMRegressionBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def _compute_target_summary(self) -> Dict[str, Dict[str, Any]]:
        summary: Dict[str, Dict[str, Any]] = {}
        for split_name, df in self.splits_raw.items():
            s = df[self.target_col].astype(float)
            summary[split_name] = {
                "mean": round(float(s.mean()), 6),
                "std": round(float(s.std(ddof=1)) if len(s) > 1 else 0.0, 6),
                "min": round(float(s.min()), 6),
                "median": round(float(s.median()), 6),
                "max": round(float(s.max()), 6),
            }
        return summary

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        prof = manifest["dataset_profile"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 线性回归 Baseline 运行记录 ({self.model_type.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **目标列**：`{self.target_col}` | **样本 ID 列**：`{self.id_col or '无 (使用 sample_index)'}`",
            f"- **特征数量**：`{len(self.final_feature_names)}`（原始 `{len(self.feature_cols)}`）",
            "",
            "## 1. 数据集输入与目标分布摘要（无副本留存）",
            "",
            "| 划分 | 样本数 | 源路径 | Mean | Std | Min | Median | Max |",
            "| :--- | ---: | :--- | ---: | ---: | ---: | ---: | ---: |",
        ]
        for s_name, cnt in prof["splits_row_count"].items():
            ts = prof["target_summary"].get(s_name, {})
            src = prof["input_sources"].get(s_name) or "In-Memory DataFrame"
            lines.append(
                f"| `{s_name}` | {cnt} | `{src}` | {ts.get('mean')} | {ts.get('std')} | {ts.get('min')} | {ts.get('median')} | {ts.get('max')} |"
            )

        lines.extend(["", "## 2. 输入审查提示", ""])
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部输入审查通过，无异常提示。")

        lines.extend([
            "",
            "## 3. 模型内生诊断摘要（LINE 原则与拟合状态）",
            "",
            f"- **Durbin-Watson (自相关, 理想 ~2.0)**：`{diag.get('durbin_watson')}`",
            f"- **Breusch-Pagan p-val (同方差 >0.05)**：`{diag.get('breusch_pagan_pvalue')}`",
            f"- **Jarque-Bera p-val (正态性 >0.05)**：`{diag.get('jarque_bera_pvalue')}`",
            f"- **Max VIF (共线性 <10)**：`{diag.get('max_vif')}`",
        ])
        if "r2_train_model_scale" in diag:
            lines.append(
                f"- **训练集拟合度 (模型尺度)**：$R^2 = {diag['r2_train_model_scale']}$，"
                f"Adj. $R^2 = {diag['adj_r2_train_model_scale']}$，$F$ 检验 $p = {diag.get('f_pvalue')}$"
            )
        if self.coefficients_df is not None and not self.coefficients_df.empty:
            top_coef = self.coefficients_df[self.coefficients_df["feature"] != "const"].sort_values(
                by="abs_std_beta", ascending=False
            ).head(5)
            lines.extend([
                "",
                "### 关键驱动特征排序（按标准化 Beta 绝对值 Top 5）",
                "",
                "| Feature | Coef | Std.Beta | p-value | Sig |",
                "| :--- | ---: | ---: | ---: | :---: |",
            ])
            for _, r in top_coef.iterrows():
                lines.append(
                    f"| `{r['feature']}` | {r['coef']:.4f} | {r['std_beta']:.4f} | {r['p_value']:.4g} | {r['significance'] or '-'} |"
                )

        lines.extend(["", "## 4. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        """将预测表、系数表、VIF 表与双总账 (run_manifest.json + run_report.md) 保存至 <output_dir>/<run_name>/。"""
        if self.predictions_df is None:
            raise RuntimeError("尚无结果可保存，请先调用 fit() 或 run()。")

        target_root = Path(output_dir) if output_dir is not None else self.output_dir
        if target_root is None:
            raise ValueError("未指定 output_dir，请在初始化或 save() 时传入输出目录。")

        run_dir = target_root / self.run_name
        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        pred_path = run_dir / "predictions.csv"
        coef_path = analysis_dir / "coefficients.csv"
        vif_path = analysis_dir / "vif.csv"
        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"

        self.predictions_df.to_csv(pred_path, index=False, encoding="utf-8")
        self.coefficients_df.to_csv(coef_path, index=False, encoding="utf-8")
        self.vif_df.to_csv(vif_path, index=False, encoding="utf-8")

        paths = {
            "predictions": str(pred_path),
            "coefficients": str(coef_path),
            "vif": str(vif_path),
            "manifest": str(manifest_path),
            "run_report": str(report_path),
        }
        manifest = {
            "run_info": {
                "baseline_family": "linear_regression",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "random_state": None,
            },
            "dataset_profile": {
                "input_sources": self.input_sources,
                "splits_row_count": {k: int(len(v)) for k, v in self.splits_raw.items()},
                "target_col": self.target_col,
                "id_col": self.id_col,
                "raw_feature_cols": self.feature_cols,
                "final_feature_names": self.final_feature_names,
                "target_summary": self._compute_target_summary(),
            },
            "model_config": {
                "feature_scaling": self.feature_scaling,
                "target_transform": self.target_transform,
                "add_polynomial": self.add_polynomial,
                "add_interactions": self.add_interactions,
                "log_features": self.log_features,
                "alpha": self.alpha,
            },
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "evaluation": "读取 predictions.csv 按 split (train/val/test) 分组计算 RMSE/MAE/R2 与泛化差距",
                "error_slicing": "通过 sample_index 或 id_col 与原输入 CSV 关联，按特征切片定位高误差样本",
                "model_interpretation": "读取 analysis/coefficients.csv (p_value/significance/std_beta) 与 analysis/vif.csv 进行机理分析与共线性排查",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMRegressionBaseline":
        """一键执行：拟合 -> 预测 -> 保存全部产物。"""
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例（比赛时直接替换此处路径与 model_type 即可）
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    # >>> 比赛实战配置区：修改为真实 CSV 路径与目标输出目录 <<<
    TRAIN_PATH = None   # 例如: "data/processed/train.csv"
    VAL_PATH = None     # 例如: "data/processed/val.csv"
    TEST_PATH = None    # 例如: "data/processed/test.csv"
    OUTPUT_DIR = None   # 例如: "outputs/linear_regression"
    TARGET_COL = "Medal_Score"
    ID_COL = "sample_id"
    SELECTED_MODEL = "ols"  # 可选: "ols", "rlm"

    if TRAIN_PATH is None:
        rng = np.random.default_rng(42)
        n = 240
        gdp = np.exp(rng.normal(3.0, 0.7, n))
        pop = np.exp(rng.normal(2.5, 0.5, n))
        athletes = 0.5 * np.log(gdp) + 0.3 * np.log(pop) + rng.normal(0, 0.2, n)
        score = 5.0 * (gdp ** 0.4) * (athletes ** 0.6) * np.exp(rng.normal(0, 0.15, n))

        full_df = pd.DataFrame({
            ID_COL: np.arange(1, n + 1),
            "GDP": gdp,
            "Population": pop,
            "Athletes_Count": athletes,
            TARGET_COL: score,
        })

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            full_df.iloc[:160].to_csv(tmp_path / "train.csv", index=False)
            full_df.iloc[160:200].to_csv(tmp_path / "val.csv", index=False)
            full_df.iloc[200:].to_csv(tmp_path / "test.csv", index=False)

            runner = MCMRegressionBaseline(
                train_data=tmp_path / "train.csv",
                val_data=tmp_path / "val.csv",
                test_data=tmp_path / "test.csv",
                target_col=TARGET_COL,
                id_col=ID_COL,
                model_type=SELECTED_MODEL,
                output_dir=tmp_path / "outputs",
                target_transform="log",
                log_features=["GDP", "Population"],
            ).run()

            print("[✓] 演示运行完成，产出文件清单：")
            for name, p in runner.saved_paths.items():
                print(f"    - {name:<14}: {p}")
            print("\n[预览] predictions.csv 前 5 行：")
            print(runner.predictions_df.head(5).round(4).to_string(index=False))
            print("\n[预览] coefficients.csv：")
            print(runner.coefficients_df.round(4).to_string(index=False))
    else:
        runner = MCMRegressionBaseline(
            train_data=TRAIN_PATH,
            val_data=VAL_PATH,
            test_data=TEST_PATH,
            target_col=TARGET_COL,
            id_col=ID_COL,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/linear_regression",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
