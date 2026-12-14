"""
MCM/ICM Baseline Series: 06 - Evaluation & Multi-Criteria Decision Baseline (纯数据处理与建模产出)

核心职责（已剥离绘图、LaTeX 与下游通用评估，独立单文件设计）：
1. 接收待评价实体/方案的指标矩阵（支持 CSV 路径或 DataFrame），及可选的 AHP 成对比较矩阵；
2. 执行评价输入审查（阻断缺失/无穷/非数值/样本量不足/判断矩阵维数不匹配；对未传指标方向、常量指标、AHP CR>=0.10 给出明确提示）；
3. 支持单次选择一种经典综合评价与决策基准：
   - 'entropy_topsis': 熵权法客观赋权 + TOPSIS 理想解距离排序
   - 'critic_topsis':  CRITIC 客观赋权（标准差×冲突度）+ TOPSIS 排序
   - 'ahp':            层次分析法赋权（含一致性检验 CR）+ 加权综合得分
   - 'ahp_topsis':     AHP 主观赋权（可选主客观组合赋权）+ TOPSIS 排序
   - 'gra':            灰色关联分析（小样本多指标评价）
4. 自动执行权重扰动敏感性分析（±delta 单指标扰动 + 等权对照）；
5. 产出 scores_and_ranks.csv、weights.csv、normalized_matrix.csv、sensitivity_perturbation.csv 与双总账。
"""

import json
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import scipy.stats as stats


class MCMEvaluationDecisionBaseline:
    """
    综合评价与多准则决策基准流水线（单模型选择 + 得分排名与权重/敏感性产物导出）
    """

    MODEL_FAMILIES = {"entropy_topsis", "critic_topsis", "ahp", "ahp_topsis", "gra"}
    RI_TABLE = {
        1: 0.00, 2: 0.00, 3: 0.58, 4: 0.90, 5: 1.12,
        6: 1.24, 7: 1.32, 8: 1.41, 9: 1.45, 10: 1.49,
        11: 1.51, 12: 1.48, 13: 1.56, 14: 1.57, 15: 1.59,
    }

    def __init__(
        self,
        data: Union[str, Path, pd.DataFrame],
        indicator_cols: Optional[List[str]] = None,
        id_col: Optional[str] = None,
        exclude_cols: Optional[List[str]] = None,
        model_type: str = "entropy_topsis",       # 'entropy_topsis', 'critic_topsis', 'ahp', 'ahp_topsis', 'gra'
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        directions: Optional[Dict[str, Union[str, Tuple[Any, ...]]]] = None,
        topsis_norm_mode: str = "vector",         # 'vector' 或 'minmax'
        ahp_matrix: Optional[Union[str, Path, pd.DataFrame, np.ndarray, List[List[float]]]] = None,
        hybrid_objective_method: Optional[str] = None,  # ahp_topsis 可选: None, 'entropy', 'critic'
        ahp_weight_ratio: float = 0.5,            # 主客观组合权重中 AHP 占比
        gra_rho: float = 0.5,                     # 灰色关联分辨系数
        gra_weight_mode: str = "entropy",         # 'entropy' 或 'equal'
        sensitivity_delta: float = 0.10,          # 权重扰动敏感性幅度（默认 ±10%）
        entropy_eps: float = 1e-4,
    ):
        """
        初始化综合评价与多准则决策基准模型。

        :param data: 待评价数据 CSV 路径或 DataFrame（每行一个评价对象）
        :param indicator_cols: 参与评价的指标列名列表；为 None 时自动选取除 id_col 与排除列外的全部列
        :param id_col: 评价对象名称/标识列（如地区名、方案名）
        :param exclude_cols: 额外排除的列名
        :param model_type: 'entropy_topsis', 'critic_topsis', 'ahp', 'ahp_topsis', 'gra'
        :param directions: 指标方向字典，支持 'benefit' (效益型), 'cost' (成本型), ('interval', (q1, q2))
        :param topsis_norm_mode: TOPSIS 规范化方式：'vector'（向量规范化）或 'minmax'
        :param ahp_matrix: AHP 成对比较矩阵（CSV 路径、DataFrame 或二维数组）
        :param hybrid_objective_method: 仅 'ahp_topsis' 可选：联合 'entropy' 或 'critic' 做主客观组合赋权
        :param ahp_weight_ratio: 主客观组合中主观 AHP 权重比例 [0, 1]
        :param gra_rho: 灰色关联分辨系数（通常取 0.5）
        :param gra_weight_mode: GRA 权重方式：'entropy' 或 'equal'
        :param sensitivity_delta: 敏感性分析扰动比例（<=0 时跳过）
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")
        if topsis_norm_mode not in {"vector", "minmax"}:
            raise ValueError("topsis_norm_mode 仅支持 'vector' 或 'minmax'。")

        self.model_type = model_clean
        self.id_col = id_col
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.directions = dict(directions) if directions else None
        self.topsis_norm_mode = topsis_norm_mode
        self.hybrid_objective_method = hybrid_objective_method
        self.ahp_weight_ratio = float(ahp_weight_ratio)
        self.gra_rho = float(gra_rho)
        self.gra_weight_mode = gra_weight_mode
        self.sensitivity_delta = float(sensitivity_delta)
        self.entropy_eps = float(entropy_eps)

        # 1. 加载评价数据
        self.raw_df, self.input_source = self._load_dataset(data, "evaluation_data")
        excludes = list(exclude_cols) if exclude_cols else []
        if id_col:
            excludes.append(id_col)
        self.indicator_cols = self._resolve_indicator_columns(self.raw_df, indicator_cols, excludes)

        # 2. 加载 AHP 判断矩阵（如有）
        self.ahp_matrix_arr: Optional[np.ndarray] = None
        self.ahp_source: Optional[str] = None
        if ahp_matrix is not None:
            self.ahp_matrix_arr, self.ahp_source = self._load_ahp_matrix(ahp_matrix)

        # 3. 审查输入
        self.audit_report = self._audit_inputs()
        self.resolved_directions = self._resolve_directions()

        # 4. 结果容器
        self.scores_and_ranks_df: Optional[pd.DataFrame] = None
        self.weights_df: Optional[pd.DataFrame] = None
        self.normalized_matrix_df: Optional[pd.DataFrame] = None
        self.sensitivity_df: Optional[pd.DataFrame] = None
        self.model_diagnostics: Dict[str, Any] = {}
        self.run_manifest: Dict[str, Any] = {}
        self.saved_paths: Dict[str, str] = {}

    @staticmethod
    def _load_dataset(data: Union[str, Path, pd.DataFrame], name: str) -> Tuple[pd.DataFrame, Optional[str]]:
        if isinstance(data, pd.DataFrame):
            return data.copy(), None
        if isinstance(data, (str, Path)):
            path = Path(data)
            if not path.exists():
                raise FileNotFoundError(f"[{name}] 未找到输入文件: {path.resolve()}")
            if path.suffix.lower() != ".csv":
                raise ValueError(f"[{name}] 仅支持 .csv 文件输入，收到: {path.name}")
            return pd.read_csv(path), str(path)
        raise TypeError(f"[{name}] 不支持的数据输入类型 {type(data).__name__}，请传入 CSV 路径或 pd.DataFrame。")

    @staticmethod
    def _resolve_indicator_columns(
        df: pd.DataFrame,
        indicator_cols: Optional[List[str]],
        exclude_cols: List[str],
    ) -> List[str]:
        excluded = {c for c in exclude_cols if c is not None}
        if indicator_cols is not None:
            resolved = [c for c in indicator_cols if c not in excluded]
            missing = [c for c in resolved if c not in df.columns]
            if missing:
                raise KeyError(f"指定的指标列在数据中不存在: {missing}")
        else:
            resolved = [c for c in df.columns if c not in excluded]
        if not resolved:
            raise ValueError("解析后可用指标列为空，请检查 indicator_cols 与 exclude_cols。")
        return resolved

    def _load_ahp_matrix(self, mat: Union[str, Path, pd.DataFrame, np.ndarray, List[List[float]]]) -> Tuple[np.ndarray, str]:
        if isinstance(mat, (str, Path)):
            p = Path(mat)
            if not p.exists():
                raise FileNotFoundError(f"[ahp_matrix] 未找到判断矩阵文件: {p.resolve()}")
            df_m = pd.read_csv(p)
            # 若首列为非数值指标名称列，自动忽略
            if not pd.api.types.is_numeric_dtype(df_m.iloc[:, 0]):
                df_m = df_m.iloc[:, 1:]
            return df_m.to_numpy(dtype=float), str(p)
        if isinstance(mat, pd.DataFrame):
            df_m = mat.copy()
            if not pd.api.types.is_numeric_dtype(df_m.iloc[:, 0]):
                df_m = df_m.iloc[:, 1:]
            return df_m.to_numpy(dtype=float), "In-Memory DataFrame"
        arr = np.asarray(mat, dtype=float)
        return arr, "In-Memory Array"

    def _audit_inputs(self) -> Dict[str, Any]:
        report: Dict[str, Any] = {
            "n_entities": int(len(self.raw_df)),
            "n_indicators": len(self.indicator_cols),
            "constant_indicators": [],
            "advisories": [],
        }
        if len(self.raw_df) < 2:
            raise ValueError("[审查拦截] 综合评价至少需要 2 个评价对象（行数 >= 2）。")

        if self.id_col and self.id_col in self.indicator_cols:
            raise ValueError(f"[审查拦截] 标识列 '{self.id_col}' 不能留在指标列中。")

        non_num = [c for c in self.indicator_cols if not pd.api.types.is_numeric_dtype(self.raw_df[c])]
        if non_num:
            raise TypeError(
                f"[审查拦截] 存在非数值指标列: {non_num}。请先通过 coding/preprocessing/02_strings_and_categorical 数值化。"
            )
        nan_cols = {k: int(v) for k, v in self.raw_df[self.indicator_cols].isna().sum().items() if v > 0}
        if nan_cols:
            raise ValueError(
                f"[审查拦截] 指标存在缺失值 (NaN): {nan_cols}。请先用 coding/preprocessing/03_missing_and_outliers 插补。"
            )
        inf_cols = {
            c: int(np.isinf(self.raw_df[c].values).sum())
            for c in self.indicator_cols
            if np.isinf(self.raw_df[c].values).any()
        }
        if inf_cols:
            raise ValueError(f"[审查拦截] 指标存在 ±Inf 异常值: {inf_cols}。")

        def _advise(code: str, msg: str, hint: str):
            report["advisories"].append({"code": code, "message": msg, "suggestion": hint})
            warnings.warn(f"[数据审查提示 | {code}] {msg} 建议: {hint}", UserWarning, stacklevel=3)

        if self.directions is None:
            _advise(
                "DEFAULT_BENEFIT_DIRECTIONS",
                "未传入 directions 指标方向配置，所有指标将默认按 'benefit'（极大型/越大越好）处理。",
                "若存在成本型（越小越好）或区间最优型指标，请显式传入 directions={'col': 'cost'}。",
            )

        const_cols = [c for c in self.indicator_cols if self.raw_df[c].nunique(dropna=False) <= 1]
        if const_cols:
            report["constant_indicators"] = const_cols
            _advise(
                "CONSTANT_INDICATORS",
                f"以下指标取值全相同（零区分度）: {const_cols}。",
                "客观赋权（熵权/CRITIC）将自动给予 0 权重，建议排查数据有效性。",
            )

        if self.model_type in {"ahp", "ahp_topsis"}:
            if self.ahp_matrix_arr is None:
                raise ValueError(f"[审查拦截] model_type='{self.model_type}' 必须提供 ahp_matrix 判断矩阵。")
            q = len(self.indicator_cols)
            if self.ahp_matrix_arr.shape != (q, q):
                raise ValueError(
                    f"[审查拦截] ahp_matrix 维数 {self.ahp_matrix_arr.shape} 与指标数量 ({q}, {q}) 不匹配。"
                )
            if np.any(self.ahp_matrix_arr <= 0) or np.isnan(self.ahp_matrix_arr).any():
                raise ValueError("[审查拦截] AHP 判断矩阵元素必须全部严格大于 0 且无 NaN。")
            recip_err = np.max(np.abs(self.ahp_matrix_arr * self.ahp_matrix_arr.T - 1.0))
            if recip_err > 1e-3:
                _advise(
                    "AHP_NON_RECIPROCAL",
                    f"AHP 判断矩阵互反性误差 max|a_ij * a_ji - 1| = {recip_err:.4f}。",
                    "请检查成对比较矩阵是否满足 a_ji = 1 / a_ij。",
                )

        return report

    def _resolve_directions(self) -> Dict[str, Any]:
        resolved: Dict[str, Any] = {}
        for col in self.indicator_cols:
            resolved[col] = self.directions.get(col, "benefit") if self.directions else "benefit"
        return resolved

    @staticmethod
    def _orient_positive_series(s: pd.Series, direction: Union[str, Tuple[Any, ...]]) -> pd.Series:
        """将任意指标正向化映射至 [0, 1]，与 coding/preprocessing/04_transforms_and_scaling 口径一致。"""
        vals = s.astype(float)
        min_v, max_v = float(vals.min()), float(vals.max())
        span = max_v - min_v
        if span < 1e-12:
            return pd.Series(0.0, index=s.index)

        if isinstance(direction, str):
            d_clean = direction.lower()
            if d_clean == "benefit":
                return (vals - min_v) / span
            if d_clean == "cost":
                return (max_v - vals) / span
            raise ValueError(f"未知指标方向: '{direction}'，可选 'benefit', 'cost' 或 ('interval', (q1, q2))。")

        if isinstance(direction, (tuple, list)) and len(direction) >= 2 and str(direction[0]).lower() == "interval":
            q1, q2 = float(direction[1][0]), float(direction[1][1])
            if q1 > q2:
                q1, q2 = q2, q1
            low_tol = float(direction[2][0]) if len(direction) >= 3 else min_v
            high_tol = float(direction[2][1]) if len(direction) >= 3 else max_v
            res = pd.Series(0.0, index=s.index, dtype=float)
            res[(vals >= q1) & (vals <= q2)] = 1.0
            below = vals < q1
            denom_l = (q1 - low_tol) if (q1 - low_tol) > 1e-12 else 1.0
            res[below] = 1.0 - (q1 - vals[below]) / denom_l
            above = vals > q2
            denom_r = (high_tol - q2) if (high_tol - q2) > 1e-12 else 1.0
            res[above] = 1.0 - (vals[above] - q2) / denom_r
            return res.clip(lower=0.0, upper=1.0)

        raise ValueError(f"不支持的指标方向格式: {direction}")

    def _compute_entropy_weights(self, X_pos: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """熵权法：映射至 [eps, 1] 后计算信息熵 e_j 与熵权 w_j。"""
        m, q = X_pos.shape
        X_shifted = np.zeros_like(X_pos, dtype=float)
        is_const = np.zeros(q, dtype=bool)
        for j in range(q):
            col = X_pos[:, j]
            c_min, c_max = col.min(), col.max()
            if c_max - c_min < 1e-12:
                X_shifted[:, j] = self.entropy_eps
                is_const[j] = True
            else:
                scaled = (col - c_min) / (c_max - c_min)
                X_shifted[:, j] = scaled * (1.0 - self.entropy_eps) + self.entropy_eps

        col_sums = np.sum(X_shifted, axis=0, keepdims=True)
        P = X_shifted / np.where(col_sums > 1e-12, col_sums, 1.0)
        ln_m = np.log(m) if m > 1 else 1.0
        with np.errstate(divide="ignore", invalid="ignore"):
            e_j = -np.sum(P * np.log(np.maximum(P, 1e-15)), axis=0) / ln_m
        e_j = np.where(is_const, 1.0, np.clip(e_j, 0.0, 1.0))
        d_j = np.maximum(1.0 - e_j, 0.0)
        d_sum = float(np.sum(d_j))
        weights = (d_j / d_sum) if d_sum > 1e-12 else np.full(q, 1.0 / q)
        return weights, e_j

    def _compute_critic_weights(self, X_pos: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """CRITIC 法：C_j = sigma_j * sum_k (1 - r_jk)。"""
        _, q = X_pos.shape
        stds = np.std(X_pos, axis=0, ddof=1) if X_pos.shape[0] > 1 else np.zeros(q)
        if q == 1:
            return np.array([1.0]), stds
        with np.errstate(divide="ignore", invalid="ignore"):
            corr = np.corrcoef(X_pos, rowvar=False)
        corr = np.nan_to_num(corr, nan=0.0)
        np.fill_diagonal(corr, 1.0)
        conflict = np.sum(1.0 - corr, axis=1)
        c_j = np.maximum(stds * conflict, 0.0)
        c_sum = float(np.sum(c_j))
        weights = (c_j / c_sum) if c_sum > 1e-12 else np.full(q, 1.0 / q)
        return weights, c_j

    def _compute_ahp_weights(self) -> Tuple[np.ndarray, Dict[str, Any]]:
        """特征向量法求解 AHP 权重，并执行 CR 一致性检验。"""
        A = self.ahp_matrix_arr
        q = A.shape[0]
        eigvals, eigvecs = np.linalg.eig(A)
        real_idx = int(np.argmax(np.real(eigvals)))
        lambda_max = float(np.real(eigvals[real_idx]))
        w_vec = np.abs(np.real(eigvecs[:, real_idx]))
        w_vec = w_vec / np.sum(w_vec)

        ci = (lambda_max - q) / (q - 1) if q > 1 else 0.0
        ri = self.RI_TABLE.get(q, 1.59)
        cr = (ci / ri) if (q > 2 and ri > 1e-12) else 0.0
        passed = bool(cr < 0.10)

        if not passed:
            warnings.warn(
                f"[AHP 一致性告警] CR = {cr:.4f} >= 0.10，判断矩阵未通过一致性检验，请复核专家打分矩阵！",
                UserWarning,
                stacklevel=2,
            )

        info = {
            "lambda_max": round(lambda_max, 6),
            "ci": round(float(ci), 6),
            "ri": float(ri),
            "cr": round(float(cr), 6),
            "consistency_passed": passed,
        }
        return w_vec, info

    def _score_matrix(
        self,
        X_pos: np.ndarray,
        R_topsis: np.ndarray,
        weights: np.ndarray,
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """根据模型类型计算 (scores, dist_pos, dist_neg, ranks)。"""
        if self.model_type in {"entropy_topsis", "critic_topsis", "ahp_topsis"}:
            r_plus = np.max(R_topsis, axis=0)
            r_minus = np.min(R_topsis, axis=0)
            d_plus = np.sqrt(np.sum(weights[None, :] * ((R_topsis - r_plus[None, :]) ** 2), axis=1))
            d_minus = np.sqrt(np.sum(weights[None, :] * ((R_topsis - r_minus[None, :]) ** 2), axis=1))
            denom = d_plus + d_minus
            scores = np.where(denom > 1e-12, d_minus / denom, 0.5)
        elif self.model_type == "ahp":
            scores = R_topsis @ weights
            d_plus = np.full(len(X_pos), np.nan)
            d_minus = np.full(len(X_pos), np.nan)
        elif self.model_type == "gra":
            ref_seq = np.max(X_pos, axis=0)
            delta = np.abs(ref_seq[None, :] - X_pos)
            d_min = float(np.min(delta))
            d_max = float(np.max(delta))
            xi = (d_min + self.gra_rho * d_max) / np.maximum(delta + self.gra_rho * d_max, 1e-12)
            scores = xi @ weights
            d_plus = np.full(len(X_pos), np.nan)
            d_minus = np.full(len(X_pos), np.nan)
        else:
            raise ValueError(f"未知模型: {self.model_type}")

        # 降序排名（1 为最优）
        ranks = pd.Series(scores).rank(ascending=False, method="min").astype(int).to_numpy()
        return scores, d_plus, d_minus, ranks

    def _run_sensitivity(
        self,
        X_pos: np.ndarray,
        R_topsis: np.ndarray,
        base_weights: np.ndarray,
        base_ranks: np.ndarray,
    ) -> Optional[pd.DataFrame]:
        if self.sensitivity_delta <= 0 or len(self.indicator_cols) < 2:
            return None

        m = len(base_ranks)
        top_k = min(3, m)
        base_topk = set(np.argsort(base_ranks)[:top_k])

        scenarios: List[Tuple[str, np.ndarray]] = [
            ("equal_weights", np.full(len(base_weights), 1.0 / len(base_weights)))
        ]
        for j, col in enumerate(self.indicator_cols):
            for sign_tag, factor in ((f"+{int(self.sensitivity_delta * 100)}%", 1.0 + self.sensitivity_delta),
                                     (f"-{int(self.sensitivity_delta * 100)}%", max(1.0 - self.sensitivity_delta, 0.0))):
                w_pert = base_weights.copy()
                w_pert[j] = w_pert[j] * factor
                w_sum = float(np.sum(w_pert))
                w_pert = (w_pert / w_sum) if w_sum > 1e-12 else base_weights.copy()
                scenarios.append((f"weight_{col}_{sign_tag}", w_pert))

        rows = []
        for sc_name, w_sc in scenarios:
            _, _, _, new_ranks = self._score_matrix(X_pos, R_topsis, w_sc)
            rho = float(stats.spearmanr(base_ranks, new_ranks).statistic)
            tau = float(stats.kendalltau(base_ranks, new_ranks).statistic)
            new_topk = set(np.argsort(new_ranks)[:top_k])
            top1_base = int(np.argmin(base_ranks))
            top1_new = int(np.argmin(new_ranks))
            rows.append({
                "scenario": sc_name,
                "spearman_rho": 1.0 if np.isnan(rho) else round(rho, 6),
                "kendall_tau": 1.0 if np.isnan(tau) else round(tau, 6),
                "top1_changed": bool(top1_base != top1_new),
                f"top{top_k}_overlap_ratio": round(len(base_topk & new_topk) / top_k, 4),
                "mean_abs_rank_shift": round(float(np.mean(np.abs(new_ranks - base_ranks))), 4),
            })
        return pd.DataFrame(rows)

    def fit(self) -> "MCMEvaluationDecisionBaseline":
        """执行正向化、赋权计算、排序打分与权重敏感性扰动全流程。"""
        # 1. 指标正向化至 [0, 1]
        pos_df = pd.DataFrame(index=self.raw_df.index)
        for col in self.indicator_cols:
            pos_df[col] = self._orient_positive_series(self.raw_df[col], self.resolved_directions[col])
        X_pos = pos_df.to_numpy(dtype=float)

        # 2. TOPSIS 规范化矩阵（vector 或 minmax）
        if self.topsis_norm_mode == "vector":
            norms = np.sqrt(np.sum(X_pos ** 2, axis=0, keepdims=True))
            R_topsis = np.where(norms > 1e-12, X_pos / np.where(norms > 1e-12, norms, 1.0), 0.0)
        else:
            R_topsis = X_pos.copy()

        # 3. 赋权计算
        ahp_info: Optional[Dict[str, Any]] = None
        if self.model_type == "entropy_topsis":
            weights, raw_info = self._compute_entropy_weights(X_pos)
            info_label = "entropy_ej"
        elif self.model_type == "critic_topsis":
            weights, raw_info = self._compute_critic_weights(X_pos)
            info_label = "critic_cj"
        elif self.model_type == "ahp":
            weights, ahp_info = self._compute_ahp_weights()
            raw_info = weights.copy()
            info_label = "ahp_eigenvector"
        elif self.model_type == "ahp_topsis":
            w_ahp, ahp_info = self._compute_ahp_weights()
            if self.hybrid_objective_method == "entropy":
                w_obj, _ = self._compute_entropy_weights(X_pos)
                weights = self.ahp_weight_ratio * w_ahp + (1.0 - self.ahp_weight_ratio) * w_obj
            elif self.hybrid_objective_method == "critic":
                w_obj, _ = self._compute_critic_weights(X_pos)
                weights = self.ahp_weight_ratio * w_ahp + (1.0 - self.ahp_weight_ratio) * w_obj
            else:
                weights = w_ahp
            weights = weights / np.sum(weights)
            raw_info = w_ahp
            info_label = "ahp_eigenvector"
        else:  # 'gra'
            if self.gra_weight_mode == "equal":
                weights = np.full(len(self.indicator_cols), 1.0 / len(self.indicator_cols))
                raw_info = weights.copy()
                info_label = "equal_weight"
            else:
                weights, raw_info = self._compute_entropy_weights(X_pos)
                info_label = "entropy_ej"

        # 4. 综合得分与排名
        scores, d_plus, d_minus, ranks = self._score_matrix(X_pos, R_topsis, weights)

        res_dict: Dict[str, Any] = {"sample_index": self.raw_df.index.to_numpy()}
        if self.id_col:
            res_dict[self.id_col] = self.raw_df[self.id_col].values
        res_dict["dist_positive"] = d_plus
        res_dict["dist_negative"] = d_minus
        res_dict["composite_score"] = scores
        res_dict["rank"] = ranks
        self.scores_and_ranks_df = pd.DataFrame(res_dict).sort_values(by="rank", ascending=True).reset_index(drop=True)

        # 5. 权重表
        w_df = pd.DataFrame({
            "indicator": self.indicator_cols,
            "direction": [str(self.resolved_directions[c]) for c in self.indicator_cols],
            info_label: raw_info,
            "weight": weights,
        })
        w_df["rank_weight"] = w_df["weight"].rank(ascending=False, method="min").astype(int)
        self.weights_df = w_df.sort_values(by="weight", ascending=False).reset_index(drop=True)

        # 6. 规范化中间矩阵表
        norm_df = pd.DataFrame(R_topsis, columns=self.indicator_cols)
        norm_df.insert(0, "sample_index", self.raw_df.index.to_numpy())
        if self.id_col:
            norm_df.insert(1, self.id_col, self.raw_df[self.id_col].values)
        self.normalized_matrix_df = norm_df

        # 7. 权重扰动敏感性分析
        self.sensitivity_df = self._run_sensitivity(X_pos, R_topsis, weights, ranks)

        self.model_diagnostics = {
            "model_type": self.model_type,
            "n_entities": int(len(self.raw_df)),
            "n_indicators": len(self.indicator_cols),
            "topsis_norm_mode": self.topsis_norm_mode if "topsis" in self.model_type else None,
            "ahp_consistency": ahp_info,
            "hybrid_objective_method": self.hybrid_objective_method if self.model_type == "ahp_topsis" else None,
            "top_indicator": str(self.weights_df.iloc[0]["indicator"]),
            "top_indicator_weight": round(float(self.weights_df.iloc[0]["weight"]), 6),
            "top1_entity": str(self.scores_and_ranks_df.iloc[0][self.id_col]) if self.id_col else int(self.scores_and_ranks_df.iloc[0]["sample_index"]),
            "top1_score": round(float(self.scores_and_ranks_df.iloc[0]["composite_score"]), 6),
            "min_spearman_under_perturbation": (
                round(float(self.sensitivity_df["spearman_rho"].min()), 6)
                if self.sensitivity_df is not None and not self.sensitivity_df.empty
                else None
            ),
        }
        return self

    def _compute_indicator_summary(self) -> Dict[str, Dict[str, float]]:
        summary: Dict[str, Dict[str, float]] = {}
        for col in self.indicator_cols:
            s = self.raw_df[col].astype(float)
            summary[col] = {
                "mean": round(float(s.mean()), 4),
                "std": round(float(s.std(ddof=1)) if len(s) > 1 else 0.0, 4),
                "min": round(float(s.min()), 4),
                "max": round(float(s.max()), 4),
            }
        return summary

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 综合评价与决策 Baseline 运行记录 ({self.model_type.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **评价对象数**：`{diag['n_entities']}` | **指标数量**：`{diag['n_indicators']}`",
            f"- **源数据**：`{self.input_source or 'In-Memory DataFrame'}`",
            "",
            "## 1. 输入审查提示",
            "",
        ]
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部输入审查通过，无异常提示。")

        lines.extend(["", "## 2. 权重分配与关键诊断", ""])
        if diag.get("ahp_consistency"):
            ac = diag["ahp_consistency"]
            lines.append(
                f"- **AHP 一致性检验**：$\\lambda_{{\\max}}={ac['lambda_max']}$, $CI={ac['ci']}$, $CR={ac['cr']}$ → **{'通过 (<0.10)' if ac['consistency_passed'] else '未通过 (>=0.10)'}**"
            )
        lines.append(f"- **最高权重指标**：`{diag['top_indicator']}`（权重 `{diag['top_indicator_weight']}`）")
        lines.append(f"- **权重扰动最低 Spearman 相关**：`{diag.get('min_spearman_under_perturbation')}`")

        lines.extend([
            "",
            "### 指标权重表 (`weights.csv`)",
            "",
            "| Rank | Indicator | Direction | Weight |",
            "| ---: | :--- | :--- | ---: |",
        ])
        for _, r in self.weights_df.iterrows():
            lines.append(f"| {int(r['rank_weight'])} | `{r['indicator']}` | `{r['direction']}` | {r['weight']:.4f} |")

        lines.extend([
            "",
            "### Top 5 综合排名预览 (`scores_and_ranks.csv`)",
            "",
            f"| Rank | {self.id_col or 'sample_index'} | Composite Score |",
            "| ---: | :--- | ---: |",
        ])
        for _, r in self.scores_and_ranks_df.head(5).iterrows():
            ent = r[self.id_col] if self.id_col else int(r["sample_index"])
            lines.append(f"| {int(r['rank'])} | `{ent}` | {r['composite_score']:.4f} |")

        lines.extend(["", "## 3. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMEvaluationDecisionBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMEvaluationDecisionBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMEvaluationDecisionBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        if self.scores_and_ranks_df is None:
            raise RuntimeError("尚无结果可保存，请先调用 fit() 或 run()。")

        target_root = Path(output_dir) if output_dir is not None else self.output_dir
        if target_root is None:
            raise ValueError("未指定 output_dir，请在初始化或 save() 时传入输出目录。")

        run_dir = target_root / self.run_name
        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        score_path = run_dir / "scores_and_ranks.csv"
        weight_path = analysis_dir / "weights.csv"
        norm_path = analysis_dir / "normalized_matrix.csv"
        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"

        self.scores_and_ranks_df.to_csv(score_path, index=False, encoding="utf-8")
        self.weights_df.to_csv(weight_path, index=False, encoding="utf-8")
        self.normalized_matrix_df.to_csv(norm_path, index=False, encoding="utf-8")

        paths: Dict[str, str] = {
            "scores_and_ranks": str(score_path),
            "weights": str(weight_path),
            "normalized_matrix": str(norm_path),
        }
        if self.sensitivity_df is not None:
            sens_path = analysis_dir / "sensitivity_perturbation.csv"
            self.sensitivity_df.to_csv(sens_path, index=False, encoding="utf-8")
            paths["sensitivity_perturbation"] = str(sens_path)
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "evaluation_and_decision",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            },
            "dataset_profile": {
                "input_source": self.input_source,
                "ahp_source": self.ahp_source,
                "n_entities": int(len(self.raw_df)),
                "id_col": self.id_col,
                "indicator_cols": self.indicator_cols,
                "directions": {k: str(v) for k, v in self.resolved_directions.items()},
                "indicator_summary": self._compute_indicator_summary(),
            },
            "model_config": {
                "topsis_norm_mode": self.topsis_norm_mode,
                "hybrid_objective_method": self.hybrid_objective_method,
                "ahp_weight_ratio": self.ahp_weight_ratio,
                "gra_rho": self.gra_rho,
                "gra_weight_mode": self.gra_weight_mode,
                "sensitivity_delta": self.sensitivity_delta,
            },
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "ranking_report": "读取 scores_and_ranks.csv 导出最终排名表与正负理想解距离",
                "weight_interpretation": "读取 analysis/weights.csv 说明主客观指标贡献度",
                "sensitivity_analysis": "读取 analysis/sensitivity_perturbation.csv 论证权重扰动下的排名鲁棒性",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMEvaluationDecisionBaseline":
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    DATA_PATH = None
    OUTPUT_DIR = None
    ID_COL = "City"
    SELECTED_MODEL = "entropy_topsis"  # 可选: 'entropy_topsis', 'critic_topsis', 'ahp', 'ahp_topsis', 'gra'

    if DATA_PATH is None:
        df_eval = pd.DataFrame({
            ID_COL: ["City_A", "City_B", "City_C", "City_D", "City_E", "City_F"],
            "GDP_Per_Capita": [8.5, 12.1, 6.2, 10.4, 7.8, 11.0],
            "PM25_Emission": [45.0, 22.0, 60.0, 30.0, 38.0, 25.0],
            "Green_Ratio": [32.0, 44.0, 28.0, 41.0, 36.0, 43.0],
            "Water_Temp": [22.5, 24.0, 14.0, 21.0, 28.0, 23.0],
        })
        dirs = {
            "GDP_Per_Capita": "benefit",
            "PM25_Emission": "cost",
            "Green_Ratio": "benefit",
            "Water_Temp": ("interval", (20.0, 25.0)),
        }
        ahp_mat = [
            [1.0, 2.0, 2.0, 3.0],
            [0.5, 1.0, 1.0, 2.0],
            [0.5, 1.0, 1.0, 2.0],
            [1 / 3, 0.5, 0.5, 1.0],
        ]

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            df_eval.to_csv(tmp_path / "cities.csv", index=False)

            r_ent = MCMEvaluationDecisionBaseline(
                data=tmp_path / "cities.csv",
                id_col=ID_COL,
                model_type="entropy_topsis",
                directions=dirs,
                output_dir=tmp_path / "outputs",
            ).run()
            print("[✓] entropy_topsis 演示产出：", r_ent.saved_paths)
            print(r_ent.scores_and_ranks_df.round(4).to_string(index=False))

            r_ahp = MCMEvaluationDecisionBaseline(
                data=tmp_path / "cities.csv",
                id_col=ID_COL,
                model_type="ahp_topsis",
                directions=dirs,
                ahp_matrix=ahp_mat,
                hybrid_objective_method="entropy",
                output_dir=tmp_path / "outputs",
            ).run()
            print("\n[✓] ahp_topsis (组合赋权) 演示产出：", r_ahp.saved_paths)
            print(r_ahp.weights_df.round(4).to_string(index=False))
    else:
        runner = MCMEvaluationDecisionBaseline(
            data=DATA_PATH,
            id_col=ID_COL,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/evaluation_decision",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
