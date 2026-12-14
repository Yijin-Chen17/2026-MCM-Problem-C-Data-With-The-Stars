"""
MCM/ICM Baseline Series: 03 - Time Series Models (纯数据处理与建模产出)

核心职责（已剥离绘图、LaTeX 与通用评估，独立单文件无外部 utils 依赖）：
1. 接收预先按时间因果划分好的训练集、验证集（可选）与测试集（可选），内置支持 CSV 文件路径或 DataFrame；
2. 执行时序完整性与因果审查（阻断缺失/无穷/非数值/时间交叠泄露，对乱序或日期断裂提示调用 coding/preprocessing/）；
3. 【特别保留】内置 `enforce_positive`（物理非负对数保护开关）：
   - 针对人口、排放、价格等严格非负或右偏物理量，模型在对数尺度下拟合与递推不确定性方差，
     并在预测与 80%/95% 置信区间输出前自动执行精确逆变换（含训练期平移量扣减），防止预测出现负值；
4. 支持单次指定一种时序模型（'arima' / 'sarimax' / 'ets' / 'naive'），可选 `test_eval_mode` 与未来 `forecast_steps` 外推；
5. 提取平稳性检验表、定阶搜索表、模型参数显著性与 Ljung-Box 白噪声检验等内生分析数据并落盘。
"""

import json
import warnings
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import scipy.stats as stats
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tsa.stattools import adfuller, kpss


class MCMTimeSeriesBaseline:
    """
    时间序列基准模型流水线（CSV/DataFrame 输入 + 单模型选择 + 预测数据与内生统计产物导出）
    """

    MODEL_FAMILIES = {"arima", "sarimax", "ets", "naive"}
    TEST_EVAL_MODES = {"refit_train_val", "from_train"}

    def __init__(
        self,
        train_data: Union[str, Path, pd.DataFrame],
        target_col: str,
        val_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        test_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        time_col: Optional[str] = None,
        freq: Optional[str] = None,
        model_type: str = "arima",                  # 'arima', 'sarimax', 'ets', 'naive'
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        order: Optional[Tuple[int, int, int]] = None,
        seasonal_order: Optional[Tuple[int, int, int, int]] = None,
        order_criterion: str = "bic",               # 'bic', 'aic'
        max_p: int = 3,
        max_q: int = 3,
        max_d: int = 2,
        seasonal: bool = False,
        seasonal_periods: Optional[int] = None,
        exog_cols: Optional[List[str]] = None,
        test_eval_mode: str = "refit_train_val",    # 'refit_train_val' 或 'from_train'
        forecast_steps: int = 0,                    # > 0 时在全部历史数据上额外向未来外推 h 步
        future_exog: Optional[Union[str, Path, pd.DataFrame]] = None,
        confidence_level: float = 0.95,
        enforce_positive: bool = False,             # 物理非负对数保护（对数变换拟合，输出前自动精确逆变换还原）
        auto_fix_time_gaps: bool = False,           # 若为 True，自动排序并线性插补缺失时间点
        random_state: int = 42,
    ):
        """
        初始化时间序列基准模型。

        :param train_data: 训练集 CSV 路径或 DataFrame
        :param target_col: 目标序列列名
        :param val_data: 验证集 CSV 路径或 DataFrame（可选，时间须晚于 train）
        :param test_data: 测试集 CSV 路径或 DataFrame（可选，时间须晚于 val）
        :param time_col: 时间戳列名（可选；为 None 时按行序索引）
        :param freq: 时间频率字符串（如 'D', 'W', 'ME', 'YE' 等；None 时自动推断）
        :param model_type: 单次选择的时序模型：'arima', 'sarimax', 'ets', 'naive'
        :param output_dir: 输出根目录；保存时将写入 <output_dir>/<run_name>/
        :param run_name: 子文件夹名称，默认与 model_type 相同
        :param order: 显式指定 (p, d, q)；为 None 时自动基于 AIC/BIC 网格定阶
        :param seasonal_order: 显式指定季节阶数 (P, D, Q, s)
        :param order_criterion: 自动定阶准则 'bic' 或 'aic'
        :param exog_cols: 外生协变量列名列表（仅 'sarimax' 使用）
        :param test_eval_mode:
            - 'refit_train_val': 先用 train 拟合预测 val；预测 test 时合并 train+val 重拟合以保持时序因果紧致
            - 'from_train': 仅用 train 拟合后一次性向后推演覆盖 val 与 test
        :param forecast_steps: 额外向未知未来外推的步长 h（默认 0 不外推；>0 时产出 future_forecast.csv）
        :param future_exog: 未来 h 步外推所需外生特征 CSV 路径或 DataFrame（当 sarimax+exog 且 forecast_steps>0 时需要）
        :param confidence_level: 置信区间水平（默认 0.95，同时输出 80% 区间）
        :param enforce_positive: 物理非负保护（仅在训练历史计算平移量并做对数拟合，点预测与置信区间输出前自动逆变换回原单位）
        :param auto_fix_time_gaps: 是否自动按日期排序并线性插补缺失时间点
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")
        if test_eval_mode not in self.TEST_EVAL_MODES:
            raise ValueError(f"未知的 test_eval_mode: '{test_eval_mode}'，可选为: {sorted(self.TEST_EVAL_MODES)}")

        self.model_type = model_clean
        self.target_col = target_col
        self.time_col = time_col
        self.freq = freq
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type

        self.order = order
        self.seasonal_order = seasonal_order
        self.order_criterion = order_criterion.lower()
        self.max_p = max_p
        self.max_q = max_q
        self.max_d = max_d
        self.seasonal = seasonal
        self.seasonal_periods = seasonal_periods
        self.exog_cols = list(exog_cols) if exog_cols else []
        self.test_eval_mode = test_eval_mode
        self.forecast_steps = forecast_steps
        self.confidence_level = confidence_level
        self.enforce_positive = enforce_positive
        self.auto_fix_time_gaps = auto_fix_time_gaps
        self.random_state = random_state

        if self.exog_cols and self.model_type != "sarimax":
            warnings.warn(
                f"[模型提示] 您指定了 exog_cols={self.exog_cols}，但当前 model_type='{self.model_type}' 不使用外生变量；"
                f"如需联合外生回归请选择 model_type='sarimax'。",
                UserWarning,
            )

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

        self.future_exog: Optional[pd.DataFrame] = None
        if future_exog is not None:
            f_exog_df, f_exog_src = self._load_dataset(future_exog, "future_exog")
            self.future_exog = f_exog_df
            self.input_sources["future_exog"] = f_exog_src

        # 2. 对齐索引与执行审查
        self.splits_indexed: Dict[str, pd.DataFrame] = {}
        self.alignment_info: Dict[str, Any] = {}
        if self.auto_fix_time_gaps:
            for k, df in self.splits_raw.items():
                aligned_df, inferred_f, info = self._align_split_df(df, fill_gaps=True)
                self.splits_indexed[k] = aligned_df
                self.alignment_info[k] = info
                if self.freq is None and inferred_f is not None:
                    self.freq = inferred_f
            audit_input = {
                k: (v.reset_index().rename(columns={"index": self.time_col}) if self.time_col and self.time_col not in v.columns else v)
                for k, v in self.splits_indexed.items()
            }
            self.audit_report = self._audit_inputs(audit_input)
        else:
            self.audit_report = self._audit_inputs(self.splits_raw)
            for k, df in self.splits_raw.items():
                aligned_df, inferred_f, info = self._align_split_df(df, fill_gaps=False)
                self.splits_indexed[k] = aligned_df
                self.alignment_info[k] = info
                if self.freq is None and inferred_f is not None:
                    self.freq = inferred_f

        # 3. 运行时属性与结果容器
        self.optimal_order: Optional[Tuple[int, int, int]] = None
        self.optimal_seasonal_order: Optional[Tuple[int, int, int, int]] = None
        self.model_fit = None

        self.predictions_df: Optional[pd.DataFrame] = None
        self.future_forecast_df: Optional[pd.DataFrame] = None
        self.stationarity_df: Optional[pd.DataFrame] = None
        self.order_selection_df: Optional[pd.DataFrame] = None
        self.model_params_df: Optional[pd.DataFrame] = None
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

    def _align_split_df(self, df: pd.DataFrame, fill_gaps: bool) -> Tuple[pd.DataFrame, Optional[str], Dict[str, Any]]:
        legacy_freq = {"M": "ME", "Y": "YE", "Q": "QE", "A": "YE", "m": "ME", "y": "YE", "q": "QE", "a": "YE"}
        work_df = df.copy()
        work_df["_orig_sample_index"] = df.index.to_numpy()
        freq = legacy_freq.get(self.freq, self.freq)
        info: Dict[str, Any] = {"sorted": False, "gaps_filled": 0, "inferred_freq": None}

        if self.time_col is not None and self.time_col in work_df.columns:
            try:
                work_df[self.time_col] = pd.to_datetime(work_df[self.time_col])
                if not work_df[self.time_col].is_monotonic_increasing:
                    work_df = work_df.sort_values(by=self.time_col).reset_index(drop=True)
                    info["sorted"] = True
                work_df = work_df.set_index(self.time_col)
            except Exception as exc:
                warnings.warn(
                    f"[时序索引提示] 无法将 '{self.time_col}' 解析为 DatetimeIndex ({exc})，改用行序整数索引。",
                    UserWarning,
                )
                work_df = work_df.reset_index(drop=True)
        else:
            work_df = work_df.reset_index(drop=True)

        resolved_freq = freq
        if isinstance(work_df.index, pd.DatetimeIndex):
            inferred = pd.infer_freq(work_df.index) if resolved_freq is None else resolved_freq
            inferred = legacy_freq.get(inferred, inferred)
            resolved_freq = inferred
            info["inferred_freq"] = resolved_freq

            if fill_gaps and resolved_freq:
                try:
                    full_range = pd.date_range(start=work_df.index[0], end=work_df.index[-1], freq=resolved_freq)
                    if len(full_range) > len(work_df):
                        n_added = len(full_range) - len(work_df)
                        warnings.warn(
                            f"[时序插补] 检测到 {n_added} 个时间断点，已按频率 '{resolved_freq}' 对齐并线性插补。",
                            UserWarning,
                        )
                        work_df = work_df.reindex(full_range)
                        cols = [self.target_col] + self.exog_cols
                        work_df[cols] = work_df[cols].interpolate(method="linear").bfill().ffill()
                        info["gaps_filled"] = int(n_added)
                except Exception:
                    pass

        return work_df, resolved_freq, info

    def _audit_inputs(self, splits: Dict[str, pd.DataFrame]) -> Dict[str, Any]:
        """时序输入审查：阻断致命异常与因果泄露，对时间乱序/断裂提示调用 coding/preprocessing/。"""
        report: Dict[str, Any] = {
            "splits_length": {k: int(len(v)) for k, v in splits.items()},
            "advisories": [],
        }

        required = [self.target_col] + self.exog_cols
        for split_name, df in splits.items():
            if df.empty:
                raise ValueError(f"[审查拦截] 时序数据集 '{split_name}' 行数为 0。")
            missing = [c for c in required if c not in df.columns]
            if missing:
                raise KeyError(f"[审查拦截] '{split_name}' 缺少必要列: {missing}")
            for c in required:
                if not pd.api.types.is_numeric_dtype(df[c]):
                    raise TypeError(f"[审查拦截] '{split_name}' 中的列 '{c}' 必须为数值类型。")
                if df[c].isna().any():
                    raise ValueError(
                        f"[审查拦截] '{split_name}' 中的列 '{c}' 存在缺失值 (NaN)。"
                        f"请先调用 coding/preprocessing/03_missing_and_outliers 或 05_timeseries_and_momentum 处理。"
                    )
                if np.isinf(df[c].values).any():
                    raise ValueError(f"[审查拦截] '{split_name}' 中的列 '{c}' 存在 ±Inf 异常值。")

        if splits["train"][self.target_col].nunique(dropna=True) <= 1:
            raise ValueError(f"[审查拦截] 训练集目标列 '{self.target_col}' 为常量（零方差），无法建立时序模型。")

        def _advise(code: str, msg: str, hint: str):
            report["advisories"].append({"code": code, "message": msg, "suggestion": hint})
            warnings.warn(f"[数据审查提示 | {code}] {msg} 建议: {hint}", UserWarning, stacklevel=3)

        if self.time_col is not None:
            bounds: Dict[str, Tuple[pd.Timestamp, pd.Timestamp]] = {}
            for split_name, df in splits.items():
                if self.time_col not in df.columns:
                    raise KeyError(f"[审查拦截] '{split_name}' 缺少指定时间列 '{self.time_col}'。")
                try:
                    ts = pd.to_datetime(df[self.time_col])
                except Exception as exc:
                    _advise(
                        "TIME_PARSE_WARNING",
                        f"'{split_name}' 时间列 '{self.time_col}' 解析失败 ({exc})。",
                        "将按样本行顺序建模，建议在外部先规范日期格式。",
                    )
                    return report

                if not ts.is_monotonic_increasing:
                    _advise(
                        "TIME_UNSORTED",
                        f"'{split_name}' 时间列 '{self.time_col}' 未按递增排序。",
                        "建议使用 coding/preprocessing/05_timeseries_and_momentum.resample_regular_series 或开启 auto_fix_time_gaps=True。",
                    )
                if ts.duplicated().any():
                    _advise(
                        "TIME_DUPLICATED",
                        f"'{split_name}' 存在重复时间戳。",
                        "请检查上游是否需要先做时间聚合去重。",
                    )
                if pd.infer_freq(ts.sort_values()) is None and len(ts) >= 4:
                    if ts.sort_values().diff().dropna().nunique() > 1:
                        _advise(
                            "TIME_GAPS_OR_IRREGULAR",
                            f"'{split_name}' 时间步长不完全均匀（存在间隔差异或日期断裂）。",
                            "建议使用 coding/preprocessing/05_timeseries_and_momentum.resample_regular_series 对齐，或开启 auto_fix_time_gaps=True。",
                        )
                bounds[split_name] = (ts.min(), ts.max())

            ordered = [k for k in ("train", "val", "test") if k in bounds]
            for i in range(len(ordered) - 1):
                c_k, n_k = ordered[i], ordered[i + 1]
                if bounds[c_k][1] >= bounds[n_k][0]:
                    raise ValueError(
                        f"[审查拦截] 时序因果划分错误: '{c_k}' 最大时间 ({bounds[c_k][1]}) >= '{n_k}' 最小时间 ({bounds[n_k][0]})，存在未来信息泄露。"
                    )

        return report

    def _fit_positive_transform(self, y_series: pd.Series) -> Tuple[pd.Series, float]:
        """仅在当前拟合集上计算非负平移量并做对数变换，返回 (变换后序列, 平移量 shift)。"""
        if not self.enforce_positive:
            return y_series.copy(), 0.0
        arr = y_series.values.astype(float)
        min_v = float(np.nanmin(arr))
        shift = abs(min_v) + 1.0 if min_v <= 0 else 0.0
        return pd.Series(np.log(arr + shift), index=y_series.index), shift

    def _inverse_positive_transform(self, arr: np.ndarray, shift: float) -> np.ndarray:
        """精确逆变换还原为原始物理量纲（exp - shift）。"""
        vals = np.asarray(arr, dtype=float)
        if not self.enforce_positive:
            return vals
        return np.exp(vals) - shift

    def _resolve_seasonal_order(self) -> Optional[Tuple[int, int, int, int]]:
        if self.model_type != "sarimax":
            return None
        if self.seasonal_order is not None:
            return self.seasonal_order
        if self.seasonal and self.seasonal_periods:
            return (1, 1, 1, int(self.seasonal_periods))
        return None

    def _check_stationarity(self, y_tr: pd.Series) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        clean_s = y_tr.dropna()
        if len(clean_s) < 10:
            summary = {"adf_p": 1.0, "kpss_p": np.nan, "is_stationary": True, "recommended_d": 0}
            df = pd.DataFrame([
                {"test": "ADF", "statistic": np.nan, "p_value": np.nan, "conclusion": "sample_too_short", "recommended_d": 0},
                {"test": "KPSS", "statistic": np.nan, "p_value": np.nan, "conclusion": "sample_too_short", "recommended_d": 0},
            ])
            return df, summary

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", FutureWarning)
            adf_stat, adf_p, _, _, _, _ = adfuller(clean_s, autolag="AIC")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                kpss_stat, kpss_p, _, _ = kpss(clean_s, regression="c", nlags="auto")
        except Exception:
            kpss_stat, kpss_p = np.nan, np.nan

        is_stat = (adf_p < 0.05) and (kpss_p > 0.05 if not np.isnan(kpss_p) else True)
        rec_d = 0
        if not is_stat:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", FutureWarning)
                diff1 = clean_s.diff().dropna()
                if len(diff1) >= 8 and adfuller(diff1, autolag="AIC")[1] < 0.05:
                    rec_d = 1
                else:
                    diff2 = diff1.diff().dropna()
                    rec_d = 2 if (len(diff2) >= 8 and adfuller(diff2, autolag="AIC")[1] < 0.05) else 1

        df = pd.DataFrame([
            {
                "test": "ADF",
                "statistic": float(adf_stat),
                "p_value": float(adf_p),
                "conclusion": "stationary" if adf_p < 0.05 else "non_stationary",
                "recommended_d": int(rec_d),
            },
            {
                "test": "KPSS",
                "statistic": float(kpss_stat) if not np.isnan(kpss_stat) else np.nan,
                "p_value": float(kpss_p) if not np.isnan(kpss_p) else np.nan,
                "conclusion": ("stationary" if kpss_p > 0.05 else "non_stationary") if not np.isnan(kpss_p) else "unavailable",
                "recommended_d": int(rec_d),
            },
        ])
        summary = {
            "adf_stat": float(adf_stat),
            "adf_p": float(adf_p),
            "kpss_stat": float(kpss_stat) if not np.isnan(kpss_stat) else None,
            "kpss_p": float(kpss_p) if not np.isnan(kpss_p) else None,
            "is_stationary": bool(is_stat),
            "recommended_d": int(rec_d),
        }
        return df, summary

    def _grid_search_order(
        self,
        y_tr: pd.Series,
        recommended_d: int,
        exog_tr: Optional[pd.DataFrame],
        seasonal_order: Optional[Tuple[int, int, int, int]],
    ) -> Tuple[int, int, int]:
        d_target = min(recommended_d, self.max_d)
        candidates = []
        use_exog = exog_tr if self.model_type == "sarimax" else None
        use_s_ord = seasonal_order if self.model_type == "sarimax" else None

        for p in range(0, self.max_p + 1):
            for q in range(0, self.max_q + 1):
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        m = SARIMAX(
                            y_tr.values,
                            exog=use_exog.values if use_exog is not None else None,
                            order=(p, d_target, q),
                            seasonal_order=use_s_ord if use_s_ord is not None else (0, 0, 0, 0),
                            enforce_stationarity=False,
                            enforce_invertibility=False,
                        ).fit(disp=False)
                        candidates.append({
                            "p": p,
                            "d": d_target,
                            "q": q,
                            "aic": float(m.aic),
                            "bic": float(m.bic),
                            "llf": float(m.llf),
                        })
                except Exception:
                    continue

        if not candidates:
            self.order_selection_df = pd.DataFrame(columns=["p", "d", "q", "aic", "bic", "llf"])
            return (1, d_target, 1)

        crit_col = "bic" if self.order_criterion == "bic" else "aic"
        cand_df = pd.DataFrame(candidates).sort_values(by=crit_col, ascending=True).reset_index(drop=True)
        self.order_selection_df = cand_df
        best = cand_df.iloc[0]
        return (int(best["p"]), int(best["d"]), int(best["q"]))

    def _fit_backend_model(
        self,
        y_trans: pd.Series,
        exog_df: Optional[pd.DataFrame],
        order: Tuple[int, int, int],
        seasonal_order: Optional[Tuple[int, int, int, int]],
    ):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if self.model_type in {"arima", "sarimax"}:
                use_exog = exog_df.values if (self.model_type == "sarimax" and exog_df is not None) else None
                use_s_ord = seasonal_order if (self.model_type == "sarimax" and seasonal_order is not None) else (0, 0, 0, 0)
                model = SARIMAX(
                    y_trans.values,
                    exog=use_exog,
                    order=order,
                    seasonal_order=use_s_ord,
                    enforce_stationarity=False,
                    enforce_invertibility=False,
                )
                return model.fit(disp=False)

            if self.model_type == "naive":
                y_vals = np.asarray(y_trans.values, dtype=float)
                if self.seasonal and self.seasonal_periods and self.seasonal_periods >= 2 and len(y_vals) >= self.seasonal_periods:
                    s = int(self.seasonal_periods)
                    method = "seasonal_naive"
                    fitted_vals = y_trans.shift(s).to_numpy(dtype=float)
                else:
                    s = 1
                    method = "last_value_naive"
                    fitted_vals = y_trans.shift(1).to_numpy(dtype=float)

                resid_vals = y_vals - fitted_vals
                valid_resid = resid_vals[~np.isnan(resid_vals)]
                res_std = (
                    float(np.std(valid_resid, ddof=1))
                    if len(valid_resid) > 1
                    else (float(np.std(valid_resid)) if len(valid_resid) == 1 else 0.0)
                )
                return SimpleNamespace(
                    method=method,
                    season_period=s,
                    history_values=y_vals,
                    fittedvalues=fitted_vals,
                    resid_std=res_std,
                    params={
                        "season_period": float(s),
                        "last_value_trans": float(y_vals[-1]),
                        "resid_std_trans": float(res_std),
                    },
                )

            sp = self.seasonal_periods if self.seasonal_periods else 4
            seasonal_type = "add" if self.seasonal else None
            model = ExponentialSmoothing(
                y_trans.values,
                trend="add",
                seasonal=seasonal_type,
                seasonal_periods=sp if self.seasonal else None,
                initialization_method="estimated",
            )
            return model.fit()

    def _forecast_steps_with_intervals(
        self,
        fit_obj,
        y_train_trans: pd.Series,
        steps: int,
        exog_future: Optional[pd.DataFrame],
        shift: float,
    ) -> Dict[str, np.ndarray]:
        if self.model_type in {"arima", "sarimax"}:
            use_exog = exog_future.values if (self.model_type == "sarimax" and exog_future is not None) else None
            f_res = fit_obj.get_forecast(steps=steps, exog=use_exog)
            point_trans = np.asarray(f_res.predicted_mean, dtype=float)
            se = np.asarray(f_res.se_mean, dtype=float)
            ci_95 = np.asarray(f_res.conf_int(alpha=1.0 - self.confidence_level), dtype=float)
            ci_80 = np.asarray(f_res.conf_int(alpha=0.20), dtype=float)
            c80_low, c80_high = ci_80[:, 0], ci_80[:, 1]
            c95_low, c95_high = ci_95[:, 0], ci_95[:, 1]
        elif self.model_type == "naive":
            hist = np.asarray(fit_obj.history_values, dtype=float)
            s = int(fit_obj.season_period)
            if fit_obj.method == "seasonal_naive":
                pattern = hist[-s:]
                point_trans = np.array([pattern[i % s] for i in range(steps)], dtype=float)
                se = np.array([fit_obj.resid_std * np.sqrt((i // s) + 1) for i in range(steps)], dtype=float)
            else:
                point_trans = np.full(steps, float(hist[-1]), dtype=float)
                se = np.array([fit_obj.resid_std * np.sqrt(i + 1) for i in range(steps)], dtype=float)
            z_95 = float(stats.norm.ppf(0.5 + self.confidence_level / 2.0))
            z_80 = float(stats.norm.ppf(0.90))
            c80_low, c80_high = point_trans - z_80 * se, point_trans + z_80 * se
            c95_low, c95_high = point_trans - z_95 * se, point_trans + z_95 * se
        else:
            point_trans = np.asarray(fit_obj.forecast(steps=steps), dtype=float)
            resid_trans = np.asarray(fit_obj.fittedvalues, dtype=float) - y_train_trans.values
            res_std = float(np.std(resid_trans))
            se = np.array([res_std * np.sqrt(i + 1) for i in range(steps)], dtype=float)
            z_95 = float(stats.norm.ppf(0.5 + self.confidence_level / 2.0))
            z_80 = float(stats.norm.ppf(0.90))
            c80_low, c80_high = point_trans - z_80 * se, point_trans + z_80 * se
            c95_low, c95_high = point_trans - z_95 * se, point_trans + z_95 * se

        return {
            "y_pred": self._inverse_positive_transform(point_trans, shift),
            "std_error": se,
            "ci_80_lower": self._inverse_positive_transform(c80_low, shift),
            "ci_80_upper": self._inverse_positive_transform(c80_high, shift),
            "ci_95_lower": self._inverse_positive_transform(c95_low, shift),
            "ci_95_upper": self._inverse_positive_transform(c95_high, shift),
        }

    def _build_ts_pred_df(
        self,
        split_name: str,
        df_indexed: pd.DataFrame,
        pred_dict: Dict[str, np.ndarray],
    ) -> pd.DataFrame:
        y_true = df_indexed[self.target_col].values
        y_pred = pred_dict["y_pred"]
        sample_idx = df_indexed["_orig_sample_index"] if "_orig_sample_index" in df_indexed.columns else np.arange(len(df_indexed))
        sample_idx_series = pd.Series(sample_idx).astype("Int64") if pd.isna(sample_idx).any() else sample_idx
        return pd.DataFrame({
            "split": split_name,
            "sample_index": sample_idx_series.values if hasattr(sample_idx_series, "values") else sample_idx_series,
            "timestamp": df_indexed.index.astype(str),
            "y_true": y_true,
            "y_pred": y_pred,
            "residual": y_true - y_pred,
            "std_error": pred_dict["std_error"],
            "ci_80_lower": pred_dict["ci_80_lower"],
            "ci_80_upper": pred_dict["ci_80_upper"],
            "ci_95_lower": pred_dict["ci_95_lower"],
            "ci_95_upper": pred_dict["ci_95_upper"],
        })

    def _extract_model_params(self, fit_obj) -> pd.DataFrame:
        if self.model_type in {"arima", "sarimax"}:
            names = getattr(fit_obj.model, "param_names", [f"param_{i}" for i in range(len(fit_obj.params))])
            return pd.DataFrame({
                "param": list(names),
                "coef": np.asarray(fit_obj.params, dtype=float),
                "std_err": np.asarray(fit_obj.bse, dtype=float),
                "z_stat": np.asarray(fit_obj.tvalues, dtype=float),
                "p_value": np.asarray(fit_obj.pvalues, dtype=float),
            })

        params_dict = getattr(fit_obj, "params", {})
        rows = []
        for k, v in params_dict.items():
            if np.isscalar(v):
                rows.append({
                    "param": str(k),
                    "coef": float(v) if v is not None else np.nan,
                    "std_err": np.nan,
                    "z_stat": np.nan,
                    "p_value": np.nan,
                })
        return pd.DataFrame(rows)

    def _build_future_index(self, last_df: pd.DataFrame, steps: int) -> pd.Index:
        if isinstance(last_df.index, pd.DatetimeIndex) and self.freq:
            try:
                return pd.date_range(start=last_df.index[-1], periods=steps + 1, freq=self.freq)[1:]
            except Exception:
                pass
        last_idx = last_df.index[-1] if len(last_df.index) > 0 else 0
        if isinstance(last_idx, (int, np.integer)):
            return pd.Index(np.arange(last_idx + 1, last_idx + 1 + steps))
        return pd.Index([f"t+{i + 1}" for i in range(steps)])

    def fit(self) -> "MCMTimeSeriesBaseline":
        """执行平稳性检测、定阶寻优、train/val/test 因果预测与内生统计产物提取。"""
        train_df = self.splits_indexed["train"]
        y_train_orig = train_df[self.target_col]
        exog_train = train_df[self.exog_cols] if self.exog_cols else None

        y_train_trans, train_shift = self._fit_positive_transform(y_train_orig)
        self.stationarity_df, stat_summary = self._check_stationarity(y_train_trans)
        self.optimal_seasonal_order = self._resolve_seasonal_order()

        if self.model_type in {"arima", "sarimax"}:
            if self.order is not None:
                self.optimal_order = self.order
                self.order_selection_df = None
            else:
                self.optimal_order = self._grid_search_order(
                    y_train_trans,
                    recommended_d=stat_summary["recommended_d"],
                    exog_tr=exog_train,
                    seasonal_order=self.optimal_seasonal_order,
                )
        else:
            self.optimal_order = None
            self.order_selection_df = None

        self.model_fit = self._fit_backend_model(
            y_train_trans,
            exog_train,
            order=self.optimal_order or (1, 0, 0),
            seasonal_order=self.optimal_seasonal_order,
        )
        fitted_trans = np.asarray(self.model_fit.fittedvalues, dtype=float)
        fitted_orig = self._inverse_positive_transform(fitted_trans, train_shift)
        nan_arr = np.full(len(train_df), np.nan)
        pred_frames = [
            self._build_ts_pred_df(
                "train",
                train_df,
                {
                    "y_pred": fitted_orig,
                    "std_error": nan_arr,
                    "ci_80_lower": nan_arr,
                    "ci_80_upper": nan_arr,
                    "ci_95_lower": nan_arr,
                    "ci_95_upper": nan_arr,
                },
            )
        ]

        val_df = self.splits_indexed.get("val")
        test_df = self.splits_indexed.get("test")

        if val_df is not None and test_df is not None and self.test_eval_mode == "from_train":
            combined_exog = (
                pd.concat([val_df[self.exog_cols], test_df[self.exog_cols]], axis=0)
                if self.exog_cols
                else None
            )
            full_pred = self._forecast_steps_with_intervals(
                self.model_fit,
                y_train_trans,
                steps=len(val_df) + len(test_df),
                exog_future=combined_exog,
                shift=train_shift,
            )
            n_val = len(val_df)
            pred_frames.append(self._build_ts_pred_df("val", val_df, {k: v[:n_val] for k, v in full_pred.items()}))
            pred_frames.append(self._build_ts_pred_df("test", test_df, {k: v[n_val:] for k, v in full_pred.items()}))
        else:
            if val_df is not None:
                exog_val = val_df[self.exog_cols] if self.exog_cols else None
                val_pred = self._forecast_steps_with_intervals(
                    self.model_fit,
                    y_train_trans,
                    steps=len(val_df),
                    exog_future=exog_val,
                    shift=train_shift,
                )
                pred_frames.append(self._build_ts_pred_df("val", val_df, val_pred))

            if test_df is not None:
                if val_df is not None and self.test_eval_mode == "refit_train_val":
                    hist_df = pd.concat([train_df, val_df], axis=0)
                    y_hist_trans, hist_shift = self._fit_positive_transform(hist_df[self.target_col])
                    exog_hist = hist_df[self.exog_cols] if self.exog_cols else None
                    test_fit_obj = self._fit_backend_model(
                        y_hist_trans,
                        exog_hist,
                        order=self.optimal_order or (1, 0, 0),
                        seasonal_order=self.optimal_seasonal_order,
                    )
                    exog_test = test_df[self.exog_cols] if self.exog_cols else None
                    test_pred = self._forecast_steps_with_intervals(
                        test_fit_obj,
                        y_hist_trans,
                        steps=len(test_df),
                        exog_future=exog_test,
                        shift=hist_shift,
                    )
                else:
                    exog_test = test_df[self.exog_cols] if self.exog_cols else None
                    test_pred = self._forecast_steps_with_intervals(
                        self.model_fit,
                        y_train_trans,
                        steps=len(test_df),
                        exog_future=exog_test,
                        shift=train_shift,
                    )
                pred_frames.append(self._build_ts_pred_df("test", test_df, test_pred))

        self.predictions_df = pd.concat(pred_frames, ignore_index=True)

        # 可选：向未来外推 forecast_steps 步
        self.future_forecast_df = None
        if self.forecast_steps > 0:
            if self.model_type == "sarimax" and self.exog_cols:
                if self.future_exog is None or len(self.future_exog) < self.forecast_steps:
                    raise ValueError(
                        f"SARIMAX 使用了外生变量 {self.exog_cols} 且 forecast_steps={self.forecast_steps} > 0，"
                        f"但未提供足够行数的 future_exog。"
                    )
                f_exog_slice = self.future_exog[self.exog_cols].iloc[: self.forecast_steps]
            else:
                f_exog_slice = None

            full_hist_df = pd.concat(
                [self.splits_indexed[k] for k in ("train", "val", "test") if k in self.splits_indexed],
                axis=0,
            )
            y_full_trans, full_shift = self._fit_positive_transform(full_hist_df[self.target_col])
            exog_full = full_hist_df[self.exog_cols] if self.exog_cols else None

            full_fit_obj = self._fit_backend_model(
                y_full_trans,
                exog_full,
                order=self.optimal_order or (1, 0, 0),
                seasonal_order=self.optimal_seasonal_order,
            )
            fut_pred = self._forecast_steps_with_intervals(
                full_fit_obj,
                y_full_trans,
                steps=self.forecast_steps,
                exog_future=f_exog_slice,
                shift=full_shift,
            )
            fut_idx = self._build_future_index(full_hist_df, self.forecast_steps)
            self.future_forecast_df = pd.DataFrame({
                "step": np.arange(1, self.forecast_steps + 1),
                "timestamp": fut_idx.astype(str),
                "point_forecast": fut_pred["y_pred"],
                "std_error": fut_pred["std_error"],
                "ci_80_lower": fut_pred["ci_80_lower"],
                "ci_80_upper": fut_pred["ci_80_upper"],
                "ci_95_lower": fut_pred["ci_95_lower"],
                "ci_95_upper": fut_pred["ci_95_upper"],
            })

        self.model_params_df = self._extract_model_params(self.model_fit)
        resid_trans = y_train_trans.values - fitted_trans
        valid_resid = resid_trans[~np.isnan(resid_trans)]
        lb_pval = None
        if len(valid_resid) > 5:
            lag = min(10, len(valid_resid) // 3)
            if lag >= 1:
                lb_df = acorr_ljungbox(valid_resid, lags=[lag], return_df=True)
                lb_pval = float(lb_df["lb_pvalue"].iloc[0])

        self.model_diagnostics = {
            "model_type": self.model_type,
            "freq": self.freq,
            "optimal_order": list(self.optimal_order) if self.optimal_order else None,
            "optimal_seasonal_order": list(self.optimal_seasonal_order) if self.optimal_seasonal_order else None,
            "aic": float(self.model_fit.aic) if hasattr(self.model_fit, "aic") else None,
            "bic": float(self.model_fit.bic) if hasattr(self.model_fit, "bic") else None,
            "ljung_box_pvalue": round(lb_pval, 6) if lb_pval is not None else None,
            "residuals_white_noise": bool(lb_pval > 0.05) if lb_pval is not None else None,
            "stationarity_summary": stat_summary,
            "enforce_positive": self.enforce_positive,
            "train_target_shift": float(train_shift),
            "test_eval_mode": self.test_eval_mode,
            "forecast_steps": self.forecast_steps,
        }
        return self

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMTimeSeriesBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMTimeSeriesBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMTimeSeriesBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def _compute_target_summary(self) -> Dict[str, Dict[str, Any]]:
        summary: Dict[str, Dict[str, Any]] = {}
        for split_name, df in self.splits_indexed.items():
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
        stat_sum = diag.get("stationarity_summary") or {}
        lines = [
            f"# 时间序列 Baseline 运行记录 ({self.model_type.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **目标列**：`{self.target_col}` | **时间列**：`{self.time_col or '行序索引'}` | **推断频率**：`{diag.get('freq') or 'N/A'}`",
            f"- **外生变量**：`{self.exog_cols or '无'}` | **test 衔接模式**：`{self.test_eval_mode}`",
            "",
            "## 1. 数据集输入与序列分布摘要（无副本留存）",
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
            lines.append("- 全部时序输入审查通过，无异常提示。")

        lines.extend([
            "",
            "## 3. 模型内生诊断摘要（平稳性、定阶与残差白噪声）",
            "",
            f"- **平稳性判断**：`is_stationary={stat_sum.get('is_stationary')}`（ADF $p={stat_sum.get('adf_p')}$，KPSS $p={stat_sum.get('kpss_p')}$，推荐差分 $d={stat_sum.get('recommended_d')}$）",
            f"- **选定阶数**：`order={diag.get('optimal_order')}` | `seasonal_order={diag.get('optimal_seasonal_order')}`",
            f"- **信息准则**：AIC=`{diag.get('aic')}` | BIC=`{diag.get('bic')}`",
            f"- **残差白噪声检验 (Ljung-Box)**：$p={diag.get('ljung_box_pvalue')}$ → `residuals_white_noise={diag.get('residuals_white_noise')}`",
            f"- **物理非负保护**：`enforce_positive={self.enforce_positive}`（训练集平移量 `{diag.get('train_target_shift')}`）",
        ])

        if self.future_forecast_df is not None and not self.future_forecast_df.empty:
            lines.extend([
                "",
                f"### 未来外推预测预览（前 {min(5, len(self.future_forecast_df))} 步 / 共 {len(self.future_forecast_df)} 步）",
                "",
                "| Step | Timestamp | Point Forecast | 95% CI Lower | 95% CI Upper |",
                "| ---: | :--- | ---: | ---: | ---: |",
            ])
            for _, r in self.future_forecast_df.head(5).iterrows():
                lines.append(
                    f"| {int(r['step'])} | `{r['timestamp']}` | {r['point_forecast']:.4f} | {r['ci_95_lower']:.4f} | {r['ci_95_upper']:.4f} |"
                )

        lines.extend(["", "## 4. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        """将预测数据、未来外推表、定阶/平稳性/参数表与双总账 (run_manifest.json + run_report.md) 保存至 <output_dir>/<run_name>/。"""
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
        if self.future_forecast_df is not None:
            fut_path = run_dir / "future_forecast.csv"
            self.future_forecast_df.to_csv(fut_path, index=False, encoding="utf-8")
            paths["future_forecast"] = str(fut_path)
        if self.stationarity_df is not None:
            stat_path = analysis_dir / "stationarity.csv"
            self.stationarity_df.to_csv(stat_path, index=False, encoding="utf-8")
            paths["stationarity"] = str(stat_path)
        if self.order_selection_df is not None and not self.order_selection_df.empty:
            ord_path = analysis_dir / "order_selection.csv"
            self.order_selection_df.to_csv(ord_path, index=False, encoding="utf-8")
            paths["order_selection"] = str(ord_path)
        if self.model_params_df is not None and not self.model_params_df.empty:
            param_path = analysis_dir / "model_params.csv"
            self.model_params_df.to_csv(param_path, index=False, encoding="utf-8")
            paths["model_params"] = str(param_path)
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "time_series",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "random_state": self.random_state,
            },
            "dataset_profile": {
                "input_sources": self.input_sources,
                "splits_row_count": {k: int(len(v)) for k, v in self.splits_indexed.items()},
                "target_col": self.target_col,
                "time_col": self.time_col,
                "exog_cols": self.exog_cols,
                "target_summary": self._compute_target_summary(),
            },
            "model_config": {
                "order": list(self.order) if self.order else None,
                "seasonal_order": list(self.seasonal_order) if self.seasonal_order else None,
                "order_criterion": self.order_criterion,
                "seasonal": self.seasonal,
                "seasonal_periods": self.seasonal_periods,
                "test_eval_mode": self.test_eval_mode,
                "forecast_steps": self.forecast_steps,
                "confidence_level": self.confidence_level,
                "enforce_positive": self.enforce_positive,
                "auto_fix_time_gaps": self.auto_fix_time_gaps,
            },
            "alignment_info": self.alignment_info,
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "evaluation": "读取 predictions.csv 按 split (train/val/test) 分组计算 RMSE/MAE/MAPE/R2/MDA 与回测误差",
                "error_slicing": "通过 sample_index 或 timestamp 与原时序 CSV 关联定位异常时段",
                "model_interpretation": "读取 analysis/stationarity.csv、analysis/order_selection.csv、analysis/model_params.csv 及 future_forecast.csv 支撑平稳性论证、定阶依据与风险区间预测",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMTimeSeriesBaseline":
        """一键执行：拟合 -> 预测 -> 保存全部产物。"""
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例（换模型只需修改 SELECTED_MODEL，结果自动分目录保存）
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    # >>> 比赛实战配置区：修改为真实 CSV 路径与目标输出目录 <<<
    TRAIN_PATH = None   # 例如: "data/processed/ts_train.csv"
    VAL_PATH = None     # 例如: "data/processed/ts_val.csv"
    TEST_PATH = None    # 例如: "data/processed/ts_test.csv"
    OUTPUT_DIR = None   # 例如: "outputs/time_series"
    TARGET_COL = "Emission"
    TIME_COL = "Date"
    SELECTED_MODEL = "arima"  # 每次选一个: "arima", "sarimax", "ets", "naive"

    if TRAIN_PATH is None:
        rng = np.random.default_rng(42)
        n = 90
        dates = pd.date_range("2018-01-01", periods=n, freq="ME")
        trend = 0.5 * np.arange(n)
        seasonal_pat = 3.5 * np.sin(2 * np.pi * np.arange(n) / 12)
        y = 20.0 + trend + seasonal_pat + rng.normal(0, 1.0, n)

        full_df = pd.DataFrame({TIME_COL: dates, TARGET_COL: y})

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            full_df.iloc[:60].to_csv(tmp_path / "train.csv", index=False)
            full_df.iloc[60:75].to_csv(tmp_path / "val.csv", index=False)
            full_df.iloc[75:].to_csv(tmp_path / "test.csv", index=False)

            for model_choice in ["arima", "ets"]:
                runner = MCMTimeSeriesBaseline(
                    train_data=tmp_path / "train.csv",
                    val_data=tmp_path / "val.csv",
                    test_data=tmp_path / "test.csv",
                    target_col=TARGET_COL,
                    time_col=TIME_COL,
                    model_type=model_choice,
                    output_dir=tmp_path / "outputs",
                    seasonal=True,
                    seasonal_periods=12,
                    enforce_positive=True,
                    forecast_steps=6,
                ).run()
                print(f"[✓] 模型 '{model_choice}' 运行完成，产出文件：")
                for k, v in runner.saved_paths.items():
                    print(f"    - {k:<16}: {v}")
            print("\n[预览] predictions.csv (val 部分前 5 行)：")
            print(runner.predictions_df[runner.predictions_df["split"] == "val"].head(5).round(4).to_string(index=False))
            print("\n[预览] future_forecast.csv：")
            print(runner.future_forecast_df.round(4).to_string(index=False))
    else:
        runner = MCMTimeSeriesBaseline(
            train_data=TRAIN_PATH,
            val_data=VAL_PATH,
            test_data=TEST_PATH,
            target_col=TARGET_COL,
            time_col=TIME_COL,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/time_series",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
