"""
MCM/ICM Baseline Series: 07 - Linear & Mixed-Integer Programming (纯数据处理与精确求解产出)

核心职责（已剥离绘图、LaTeX 与下游通用评估，独立单文件设计）：
1. 接收线性/混合整数规划模型输入，同时支持：
   - CSV/DataFrame 表驱动模式：variables_data (变量定义与目标系数) + constraints_data (每行一条约束)
   - Python 矩阵直传模式：c, A_ub, b_ub, A_eq, b_eq, bounds, integrality
2. 执行规划模型审查（阻断维度错配、系数 NaN/Inf、上下界倒置、LP 遇整数变量冲突；提示未定边界或空约束）；
3. 支持单次选择求解模式：
   - 'lp':   连续线性规划（HiGHS 求解器，支持对偶影子价格与可选 lp_relax=True 松弛界求解）
   - 'milp': 混合整数规划（支持连续、整数与 0-1 二元变量）
4. 自动计算约束松弛量与瓶颈紧约束标记、LP 影子价格（严格对齐 min/max 与 <=/>=/== 方向）以及 RHS 右端项敏感性扰动；
5. 产出 decisions.csv、constraints_slack.csv、shadow_prices.csv、rhs_sensitivity.csv 与双总账。
"""

import json
import time
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd
from scipy.optimize import Bounds, LinearConstraint, linprog, milp


class MCMProgrammingBaseline:
    """
    线性规划与混合整数精确规划基准流水线（HiGHS 求解器 + 决策变量与瓶颈/敏感性分析导出）
    """

    MODEL_FAMILIES = {"lp", "milp"}
    SENSES = {"min", "max"}

    def __init__(
        self,
        # --- 模式 A: CSV / DataFrame 表驱动输入 ---
        variables_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        constraints_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        # --- 模式 B: 矩阵直传输入 ---
        c: Optional[Sequence[float]] = None,
        A_ub: Optional[Union[np.ndarray, Sequence[Sequence[float]]]] = None,
        b_ub: Optional[Sequence[float]] = None,
        A_eq: Optional[Union[np.ndarray, Sequence[Sequence[float]]]] = None,
        b_eq: Optional[Sequence[float]] = None,
        bounds: Optional[Sequence[Tuple[Optional[float], Optional[float]]]] = None,
        integrality: Optional[Sequence[int]] = None,
        var_names: Optional[List[str]] = None,
        constraint_names: Optional[List[str]] = None,
        # --- 求解与输出配置 ---
        sense: str = "min",                       # 'min' 或 'max'
        model_type: str = "lp",                   # 'lp' 或 'milp'
        lp_relax: bool = False,                   # 当 model_type='lp' 但存在整数变量时，是否强制做 LP 松弛求解
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        sensitivity_delta: float = 0.10,          # RHS 瓶颈敏感性扰动幅度 (<=0 跳过)
        max_sensitivity_constraints: int = 15,    # 最多对前 N 条紧约束/约束执行重求扰动
        time_limit: Optional[float] = None,       # 求解器时间上限（秒）
    ):
        """
        初始化精确规划基准流水线。
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")
        sense_clean = sense.lower()
        if sense_clean not in self.SENSES:
            raise ValueError(f"未知的优化方向 sense: '{sense}'，可选 'min' 或 'max'。")

        self.model_type = model_clean
        self.sense = sense_clean
        self.lp_relax = lp_relax
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.sensitivity_delta = float(sensitivity_delta)
        self.max_sensitivity_constraints = int(max_sensitivity_constraints)
        self.time_limit = time_limit

        self.input_sources: Dict[str, Optional[str]] = {}
        self.audit_report: Dict[str, Any] = {"advisories": []}

        # 统一解析为内部规范结构
        self.var_names: List[str] = []
        self.var_types: List[str] = []
        self.c_orig: np.ndarray = np.array([], dtype=float)
        self.lb: np.ndarray = np.array([], dtype=float)
        self.ub: np.ndarray = np.array([], dtype=float)
        self.integrality: np.ndarray = np.array([], dtype=int)

        # 统一存储所有约束（保留原始 sense 以便计算真实松弛量与影子价格符号）
        self.constraints_records: List[Dict[str, Any]] = []

        if variables_data is not None:
            self._parse_tabular_inputs(variables_data, constraints_data)
        elif c is not None:
            self._parse_matrix_inputs(c, A_ub, b_ub, A_eq, b_eq, bounds, integrality, var_names, constraint_names)
        else:
            raise ValueError("必须提供 variables_data（CSV/DataFrame 模式）或目标系数向量 c（矩阵模式）。")

        self._audit_problem()

        # 结果容器
        self.solve_result = None
        self.decisions_df: Optional[pd.DataFrame] = None
        self.constraints_slack_df: Optional[pd.DataFrame] = None
        self.shadow_prices_df: Optional[pd.DataFrame] = None
        self.rhs_sensitivity_df: Optional[pd.DataFrame] = None
        self.model_diagnostics: Dict[str, Any] = {}
        self.run_manifest: Dict[str, Any] = {}
        self.saved_paths: Dict[str, str] = {}

    @staticmethod
    def _load_table(data: Union[str, Path, pd.DataFrame], name: str) -> Tuple[pd.DataFrame, Optional[str]]:
        if isinstance(data, pd.DataFrame):
            return data.copy(), None
        if isinstance(data, (str, Path)):
            p = Path(data)
            if not p.exists():
                raise FileNotFoundError(f"[{name}] 未找到输入文件: {p.resolve()}")
            if p.suffix.lower() != ".csv":
                raise ValueError(f"[{name}] 仅支持 .csv 文件输入，收到: {p.name}")
            return pd.read_csv(p), str(p)
        raise TypeError(f"[{name}] 不支持的输入类型 {type(data).__name__}")

    def _parse_tabular_inputs(
        self,
        variables_data: Union[str, Path, pd.DataFrame],
        constraints_data: Optional[Union[str, Path, pd.DataFrame]],
    ):
        var_df, var_src = self._load_table(variables_data, "variables_data")
        self.input_sources["variables"] = var_src

        for req_col in ("var_name", "obj_coef"):
            if req_col not in var_df.columns:
                raise KeyError(f"[variables_data] 缺少必要列 '{req_col}'。")
        if var_df.empty:
            raise ValueError("[审查拦截] variables_data 不能为空。")

        self.var_names = [str(v) for v in var_df["var_name"].tolist()]
        if len(set(self.var_names)) != len(self.var_names):
            raise ValueError("[审查拦截] variables_data 中存在重复的 var_name。")

        self.c_orig = pd.to_numeric(var_df["obj_coef"], errors="raise").to_numpy(dtype=float)

        n_vars = len(self.var_names)
        raw_types = (
            [str(t).strip().lower() for t in var_df["var_type"].fillna("continuous")]
            if "var_type" in var_df.columns
            else ["continuous"] * n_vars
        )
        lb_col = var_df["lb"].tolist() if "lb" in var_df.columns else [0.0] * n_vars
        ub_col = var_df["ub"].tolist() if "ub" in var_df.columns else [np.inf] * n_vars

        lbs, ubs, integs, vtypes = [], [], [], []
        for idx, vt in enumerate(raw_types):
            l_val = 0.0 if (lb_col[idx] is None or (isinstance(lb_col[idx], float) and np.isnan(lb_col[idx]))) else float(lb_col[idx])
            u_val = np.inf if (ub_col[idx] is None or (isinstance(ub_col[idx], float) and np.isnan(ub_col[idx]))) else float(ub_col[idx])
            if vt in {"continuous", "cont", "float"}:
                integs.append(0)
                vtypes.append("continuous")
                lbs.append(l_val)
                ubs.append(u_val)
            elif vt in {"integer", "int"}:
                integs.append(1)
                vtypes.append("integer")
                lbs.append(l_val)
                ubs.append(u_val)
            elif vt in {"binary", "bin", "0-1"}:
                integs.append(1)
                vtypes.append("binary")
                lbs.append(max(0.0, l_val) if "lb" in var_df.columns else 0.0)
                ubs.append(min(1.0, u_val) if "ub" in var_df.columns else 1.0)
            else:
                raise ValueError(f"[审查拦截] 未知的变量类型 '{vt}'（支持 continuous / integer / binary）。")

        self.lb = np.asarray(lbs, dtype=float)
        self.ub = np.asarray(ubs, dtype=float)
        self.integrality = np.asarray(integs, dtype=int)
        self.var_types = vtypes

        if constraints_data is not None:
            con_df, con_src = self._load_table(constraints_data, "constraints_data")
            self.input_sources["constraints"] = con_src
            for req in ("sense", "rhs"):
                if req not in con_df.columns:
                    raise KeyError(f"[constraints_data] 缺少必要列 '{req}'。")
            missing_v = [v for v in self.var_names if v not in con_df.columns]
            if missing_v:
                raise KeyError(f"[constraints_data] 缺少变量系数列: {missing_v}")

            has_name = "constraint_name" in con_df.columns
            for r_i, row in con_df.iterrows():
                c_name = str(row["constraint_name"]) if has_name and pd.notna(row["constraint_name"]) else f"C_{r_i + 1}"
                s_raw = str(row["sense"]).strip()
                if s_raw in {"<=", "le"}:
                    s_norm = "<="
                elif s_raw in {">=", "ge"}:
                    s_norm = ">="
                elif s_raw in {"==", "=", "eq"}:
                    s_norm = "=="
                else:
                    raise ValueError(f"[审查拦截] 约束 '{c_name}' 出现未知符号 sense='{s_raw}'（仅支持 <=, >=, ==）。")
                coeffs = row[self.var_names].to_numpy(dtype=float)
                rhs_val = float(row["rhs"])
                self.constraints_records.append({
                    "name": c_name,
                    "coeffs": coeffs,
                    "sense": s_norm,
                    "rhs": rhs_val,
                })

    def _parse_matrix_inputs(
        self,
        c: Sequence[float],
        A_ub: Optional[Union[np.ndarray, Sequence[Sequence[float]]]],
        b_ub: Optional[Sequence[float]],
        A_eq: Optional[Union[np.ndarray, Sequence[Sequence[float]]]],
        b_eq: Optional[Sequence[float]],
        bounds: Optional[Sequence[Tuple[Optional[float], Optional[float]]]],
        integrality: Optional[Sequence[int]],
        var_names: Optional[List[str]],
        constraint_names: Optional[List[str]],
    ):
        self.input_sources["mode"] = "In-Memory Matrices"
        self.c_orig = np.asarray(c, dtype=float).ravel()
        n_vars = len(self.c_orig)
        self.var_names = list(var_names) if var_names is not None else [f"x_{i + 1}" for i in range(n_vars)]
        if len(self.var_names) != n_vars:
            raise ValueError(f"var_names 长度 ({len(self.var_names)}) 与 c 长度 ({n_vars}) 不匹配。")

        if bounds is None:
            self.lb = np.zeros(n_vars, dtype=float)
            self.ub = np.full(n_vars, np.inf, dtype=float)
        else:
            if len(bounds) != n_vars:
                raise ValueError(f"bounds 长度 ({len(bounds)}) 与变量数 ({n_vars}) 不匹配。")
            self.lb = np.array([-np.inf if b[0] is None else float(b[0]) for b in bounds], dtype=float)
            self.ub = np.array([np.inf if b[1] is None else float(b[1]) for b in bounds], dtype=float)

        if integrality is None:
            self.integrality = np.zeros(n_vars, dtype=int)
        else:
            self.integrality = np.asarray(integrality, dtype=int).ravel()
            if len(self.integrality) != n_vars:
                raise ValueError(f"integrality 长度 ({len(self.integrality)}) 与变量数 ({n_vars}) 不匹配。")

        self.var_types = [
            ("binary" if (self.integrality[i] == 1 and self.lb[i] == 0.0 and self.ub[i] == 1.0)
             else ("integer" if self.integrality[i] > 0 else "continuous"))
            for i in range(n_vars)
        ]

        c_idx = 0
        if A_ub is not None:
            A_u = np.asarray(A_ub, dtype=float)
            b_u = np.asarray(b_ub, dtype=float).ravel()
            if A_u.ndim != 2 or A_u.shape[1] != n_vars or A_u.shape[0] != len(b_u):
                raise ValueError(f"[审查拦截] A_ub {A_u.shape} / b_ub {b_u.shape} 与变量数 {n_vars} 维数不匹配。")
            for i in range(A_u.shape[0]):
                cname = constraint_names[c_idx] if (constraint_names and c_idx < len(constraint_names)) else f"C_ub_{i + 1}"
                self.constraints_records.append({"name": cname, "coeffs": A_u[i], "sense": "<=", "rhs": float(b_u[i])})
                c_idx += 1

        if A_eq is not None:
            A_e = np.asarray(A_eq, dtype=float)
            b_e = np.asarray(b_eq, dtype=float).ravel()
            if A_e.ndim != 2 or A_e.shape[1] != n_vars or A_e.shape[0] != len(b_e):
                raise ValueError(f"[审查拦截] A_eq {A_e.shape} / b_eq {b_e.shape} 与变量数 {n_vars} 维数不匹配。")
            for i in range(A_e.shape[0]):
                cname = constraint_names[c_idx] if (constraint_names and c_idx < len(constraint_names)) else f"C_eq_{i + 1}"
                self.constraints_records.append({"name": cname, "coeffs": A_e[i], "sense": "==", "rhs": float(b_e[i])})
                c_idx += 1

    def _audit_problem(self):
        """审查规划系数矩阵、界限合法性及求解模式兼容性。"""
        def _advise(code: str, msg: str, hint: str):
            self.audit_report["advisories"].append({"code": code, "message": msg, "suggestion": hint})
            warnings.warn(f"[规划审查提示 | {code}] {msg} 建议: {hint}", UserWarning, stacklevel=3)

        if np.isnan(self.c_orig).any() or np.isinf(self.c_orig).any():
            raise ValueError("[审查拦截] 目标函数系数 c 中存在 NaN 或 ±Inf。")
        if np.isnan(self.lb).any() or np.isnan(self.ub).any():
            raise ValueError("[审查拦截] 变量上下界存在 NaN。")
        if np.any(self.lb > self.ub):
            bad_vars = [self.var_names[i] for i in range(len(self.var_names)) if self.lb[i] > self.ub[i]]
            raise ValueError(f"[审查拦截] 以下变量下界 lb 大于上界 ub: {bad_vars}。")

        for rec in self.constraints_records:
            if np.isnan(rec["coeffs"]).any() or np.isinf(rec["coeffs"]).any():
                raise ValueError(f"[审查拦截] 约束 '{rec['name']}' 系数存在 NaN 或 ±Inf。")
            if np.isnan(rec["rhs"]) or np.isinf(rec["rhs"]):
                raise ValueError(f"[审查拦截] 约束 '{rec['name']}' 右端项 rhs 存在 NaN 或 ±Inf。")

        if not self.constraints_records:
            _advise(
                "NO_EXPLICIT_CONSTRAINTS",
                "未传入任何线性约束，模型仅受变量上下界约束。",
                "若无界可能导致目标发散 (Unbounded)。",
            )

        has_int = bool(np.any(self.integrality > 0))
        if self.model_type == "lp" and has_int:
            if self.lp_relax:
                _advise(
                    "LP_RELAXATION_APPLIED",
                    "检测到整数/二元变量但开启了 model_type='lp' 与 lp_relax=True。",
                    "当前将忽略整数约束求 LP 松弛界，可用于与 MILP 整数精确解对比 Gap。",
                )
            else:
                raise ValueError(
                    "[审查拦截] 存在整数/二元决策变量，但当前 model_type='lp' 且 lp_relax=False。"
                    "请切换为 model_type='milp'，或显式设置 lp_relax=True 求解松弛界。"
                )

        if self.model_type == "milp" and not has_int:
            _advise(
                "NO_INTEGER_VARS_IN_MILP",
                "当前 model_type='milp' 但全部变量均为连续型。",
                "纯连续问题改用 model_type='lp' 可额外获得对偶影子价格 (shadow_prices.csv)。",
            )

    def _build_solver_matrices(
        self,
        records: List[Dict[str, Any]],
    ) -> Tuple[Optional[np.ndarray], Optional[np.ndarray], Optional[np.ndarray], Optional[np.ndarray], List[int], List[int]]:
        """将统一约束拆分为 (A_ub, b_ub, A_eq, b_eq)，并记录每条约束映射索引以便还原影子价格。"""
        ub_rows, ub_rhs, ub_orig_indices = [], [], []
        eq_rows, eq_rhs, eq_orig_indices = [], [], []
        for idx, rec in enumerate(records):
            if rec["sense"] == "<=":
                ub_rows.append(rec["coeffs"])
                ub_rhs.append(rec["rhs"])
                ub_orig_indices.append(idx)
            elif rec["sense"] == ">=":
                ub_rows.append(-rec["coeffs"])
                ub_rhs.append(-rec["rhs"])
                ub_orig_indices.append(idx)
            else:
                eq_rows.append(rec["coeffs"])
                eq_rhs.append(rec["rhs"])
                eq_orig_indices.append(idx)

        A_ub = np.vstack(ub_rows) if ub_rows else None
        b_ub = np.asarray(ub_rhs, dtype=float) if ub_rhs else None
        A_eq = np.vstack(eq_rows) if eq_rows else None
        b_eq = np.asarray(eq_rhs, dtype=float) if eq_rhs else None
        return A_ub, b_ub, A_eq, b_eq, ub_orig_indices, eq_orig_indices

    def _solve_once(self, records: List[Dict[str, Any]]):
        c_solver = self.c_orig if self.sense == "min" else -self.c_orig
        A_ub, b_ub, A_eq, b_eq, ub_map, eq_map = self._build_solver_matrices(records)
        options: Dict[str, Any] = {}
        if self.time_limit is not None:
            options["time_limit"] = float(self.time_limit)

        if self.model_type == "lp":
            bounds_list = [(float(self.lb[i]), None if np.isinf(self.ub[i]) else float(self.ub[i])) for i in range(len(self.c_orig))]
            # linprog 默认 bounds 下界为 None 表示无下界，这里显式传递 lb
            bounds_list = [(-np.inf if np.isinf(self.lb[i]) and self.lb[i] < 0 else float(self.lb[i]),
                            np.inf if np.isinf(self.ub[i]) else float(self.ub[i])) for i in range(len(self.c_orig))]
            res = linprog(
                c=c_solver,
                A_ub=A_ub,
                b_ub=b_ub,
                A_eq=A_eq,
                b_eq=b_eq,
                bounds=bounds_list,
                method="highs",
                options=options or None,
            )
            return res, ub_map, eq_map

        # MILP
        lin_cons = []
        if A_ub is not None:
            lin_cons.append(LinearConstraint(A_ub, -np.inf, b_ub))
        if A_eq is not None:
            lin_cons.append(LinearConstraint(A_eq, b_eq, b_eq))
        res = milp(
            c=c_solver,
            integrality=self.integrality,
            bounds=Bounds(self.lb, self.ub),
            constraints=lin_cons if lin_cons else (),
            options=options or None,
        )
        return res, ub_map, eq_map

    def fit(self) -> "MCMProgrammingBaseline":
        """求解规划模型，提取决策变量、约束松弛、影子价格与 RHS 敏感性分析。"""
        t0 = time.perf_counter()
        res, ub_map, eq_map = self._solve_once(self.constraints_records)
        solve_sec = time.perf_counter() - t0
        self.solve_result = res

        success = bool(getattr(res, "success", False))
        x_opt = np.asarray(res.x, dtype=float) if (success and res.x is not None) else np.full(len(self.c_orig), np.nan)
        obj_opt = (float(res.fun) if self.sense == "min" else float(-res.fun)) if (success and res.fun is not None) else None

        if not success:
            warnings.warn(
                f"[规划求解未收敛/不可行] status={getattr(res, 'status', None)}, message={getattr(res, 'message', '')}",
                UserWarning,
            )

        # 1. decisions.csv
        self.decisions_df = pd.DataFrame({
            "var_index": np.arange(len(self.var_names)),
            "var_name": self.var_names,
            "var_type": self.var_types,
            "obj_coef": self.c_orig,
            "lb": self.lb,
            "ub": self.ub,
            "opt_value": x_opt,
            "obj_contribution": self.c_orig * x_opt if success else np.nan,
        })

        # 2. constraints_slack.csv & shadow_prices.csv
        slack_rows = []
        shadow_map: Dict[int, float] = {}
        if self.model_type == "lp" and success:
            ineq_m = getattr(getattr(res, "ineqlin", None), "marginals", None)
            eq_m = getattr(getattr(res, "eqlin", None), "marginals", None)
            if ineq_m is not None:
                for pos, orig_idx in enumerate(ub_map):
                    raw_m = float(ineq_m[pos])
                    orig_sense = self.constraints_records[orig_idx]["sense"]
                    # <= 约束: d(min_obj)/db = raw_m; >= 约束因取反: d(min_obj)/db = -raw_m
                    min_shadow = raw_m if orig_sense == "<=" else -raw_m
                    shadow_map[orig_idx] = min_shadow if self.sense == "min" else -min_shadow
            if eq_m is not None:
                for pos, orig_idx in enumerate(eq_map):
                    raw_m = float(eq_m[pos])
                    shadow_map[orig_idx] = raw_m if self.sense == "min" else -raw_m

        shadow_rows = []
        for idx, rec in enumerate(self.constraints_records):
            if success:
                lhs = float(np.dot(rec["coeffs"], x_opt))
                rhs = float(rec["rhs"])
                if rec["sense"] == "<=":
                    slack = rhs - lhs
                elif rec["sense"] == ">=":
                    slack = lhs - rhs
                else:
                    slack = abs(rhs - lhs)
                util = (lhs / rhs) if abs(rhs) > 1e-12 else np.nan
                is_binding = bool(abs(slack) <= 1e-6)
            else:
                lhs, rhs, slack, util, is_binding = np.nan, float(rec["rhs"]), np.nan, np.nan, False

            slack_rows.append({
                "constraint_name": rec["name"],
                "sense": rec["sense"],
                "lhs_value": lhs,
                "rhs_value": rhs,
                "slack": slack,
                "utilization_ratio": util,
                "is_binding": is_binding,
            })
            if idx in shadow_map:
                shadow_rows.append({
                    "constraint_name": rec["name"],
                    "sense": rec["sense"],
                    "shadow_price": shadow_map[idx],
                    "is_binding": is_binding,
                })

        self.constraints_slack_df = pd.DataFrame(slack_rows)
        self.shadow_prices_df = pd.DataFrame(shadow_rows) if shadow_rows else None

        # 3. RHS 敏感性扰动分析（优先挑紧约束，最多 max_sensitivity_constraints 条）
        self.rhs_sensitivity_df = None
        if success and self.sensitivity_delta > 0 and self.constraints_records:
            binding_indices = [i for i, r in enumerate(slack_rows) if r["is_binding"]]
            non_binding_indices = [i for i in range(len(slack_rows)) if i not in binding_indices]
            target_indices = (binding_indices + non_binding_indices)[: self.max_sensitivity_constraints]

            sens_rows = []
            for idx in target_indices:
                base_rec = self.constraints_records[idx]
                base_rhs = float(base_rec["rhs"])
                step = abs(base_rhs) * self.sensitivity_delta if abs(base_rhs) > 1e-9 else self.sensitivity_delta
                for sign_label, delta_val in ((f"+{int(self.sensitivity_delta * 100)}%", step),
                                              (f"-{int(self.sensitivity_delta * 100)}%", -step)):
                    pert_records = [dict(r) for r in self.constraints_records]
                    new_rhs = base_rhs + delta_val
                    pert_records[idx]["rhs"] = new_rhs
                    p_res, _, _ = self._solve_once(pert_records)
                    p_ok = bool(getattr(p_res, "success", False))
                    p_obj = (float(p_res.fun) if self.sense == "min" else float(-p_res.fun)) if (p_ok and p_res.fun is not None) else np.nan
                    sens_rows.append({
                        "constraint_name": base_rec["name"],
                        "perturbation": sign_label,
                        "base_rhs": base_rhs,
                        "new_rhs": new_rhs,
                        "feasible": p_ok,
                        "new_objective": p_obj,
                        "objective_delta": (p_obj - obj_opt) if p_ok else np.nan,
                    })
            self.rhs_sensitivity_df = pd.DataFrame(sens_rows)

        n_binding = int(self.constraints_slack_df["is_binding"].sum()) if not self.constraints_slack_df.empty else 0
        n_nonzero = int(np.sum(np.abs(x_opt) > 1e-8)) if success else 0
        self.model_diagnostics = {
            "model_type": self.model_type,
            "sense": self.sense,
            "lp_relax": self.lp_relax if self.model_type == "lp" else False,
            "solver": "highs",
            "success": success,
            "status": int(getattr(res, "status", -1)),
            "message": str(getattr(res, "message", "")),
            "optimal_objective": obj_opt,
            "solve_seconds": round(solve_sec, 6),
            "mip_gap": float(res.mip_gap) if hasattr(res, "mip_gap") and res.mip_gap is not None else None,
            "n_variables": len(self.var_names),
            "n_nonzero_variables": n_nonzero,
            "n_constraints": len(self.constraints_records),
            "n_binding_constraints": n_binding,
            "binding_constraint_names": (
                self.constraints_slack_df.loc[self.constraints_slack_df["is_binding"], "constraint_name"].tolist()
                if not self.constraints_slack_df.empty
                else []
            ),
        }
        return self

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 精确规划 Baseline 运行记录 ({self.model_type.upper()} / {self.sense.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **求解器**：`HiGHS` | **求解状态**：`success={diag['success']}` (`{diag['message']}`)",
            f"- **最优目标值**：`{diag['optimal_objective']}` | **求解耗时**：`{diag['solve_seconds']}s`",
            f"- **变量总数 / 非零变量**：`{diag['n_variables']} / {diag['n_nonzero_variables']}` | **约束总数 / 紧约束**：`{diag['n_constraints']} / {diag['n_binding_constraints']}`",
            "",
            "## 1. 输入审查提示",
            "",
        ]
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部规划输入审查通过，无异常提示。")

        if self.decisions_df is not None and not self.decisions_df.empty:
            lines.extend([
                "",
                "## 2. 最优决策变量预览（前 10 项）",
                "",
                "| Variable | Type | Obj Coef | Optimal Value | Contribution |",
                "| :--- | :--- | ---: | ---: | ---: |",
            ])
            for _, r in self.decisions_df.head(10).iterrows():
                ov = f"{r['opt_value']:.4f}" if pd.notna(r["opt_value"]) else "NaN"
                oc = f"{r['obj_contribution']:.4f}" if pd.notna(r["obj_contribution"]) else "NaN"
                lines.append(f"| `{r['var_name']}` | `{r['var_type']}` | {r['obj_coef']:.4f} | {ov} | {oc} |")

        if diag["binding_constraint_names"]:
            lines.extend(["", "## 3. 系统瓶颈紧约束 (`slack == 0`)", ""])
            for bname in diag["binding_constraint_names"]:
                lines.append(f"- `{bname}`")

        lines.extend(["", "## 4. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMProgrammingBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMProgrammingBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMProgrammingBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        if self.decisions_df is None:
            raise RuntimeError("尚无求解结果可保存，请先调用 fit() 或 run()。")

        target_root = Path(output_dir) if output_dir is not None else self.output_dir
        if target_root is None:
            raise ValueError("未指定 output_dir，请在初始化或 save() 时传入输出目录。")

        run_dir = target_root / self.run_name
        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        dec_path = run_dir / "decisions.csv"
        slack_path = analysis_dir / "constraints_slack.csv"
        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"

        self.decisions_df.to_csv(dec_path, index=False, encoding="utf-8")
        self.constraints_slack_df.to_csv(slack_path, index=False, encoding="utf-8")

        paths: Dict[str, str] = {
            "decisions": str(dec_path),
            "constraints_slack": str(slack_path),
        }
        if self.shadow_prices_df is not None:
            sp_path = analysis_dir / "shadow_prices.csv"
            self.shadow_prices_df.to_csv(sp_path, index=False, encoding="utf-8")
            paths["shadow_prices"] = str(sp_path)
        if self.rhs_sensitivity_df is not None and not self.rhs_sensitivity_df.empty:
            sens_path = analysis_dir / "rhs_sensitivity.csv"
            self.rhs_sensitivity_df.to_csv(sens_path, index=False, encoding="utf-8")
            paths["rhs_sensitivity"] = str(sens_path)
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "linear_and_integer_programming",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            },
            "problem_profile": {
                "input_sources": self.input_sources,
                "sense": self.sense,
                "var_names": self.var_names,
                "var_types": self.var_types,
                "n_constraints": len(self.constraints_records),
            },
            "model_config": {
                "lp_relax": self.lp_relax,
                "sensitivity_delta": self.sensitivity_delta,
                "max_sensitivity_constraints": self.max_sensitivity_constraints,
                "time_limit": self.time_limit,
            },
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "optimal_plan": "读取 decisions.csv 获取各决策变量最优取值与目标贡献",
                "bottleneck_analysis": "读取 analysis/constraints_slack.csv (is_binding=True) 与 analysis/shadow_prices.csv 识别系统资源瓶颈",
                "sensitivity_analysis": "读取 analysis/rhs_sensitivity.csv 量化关键约束放宽/收紧对目标值的影响",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMProgrammingBaseline":
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    VARS_PATH = None
    CONS_PATH = None
    OUTPUT_DIR = None
    SELECTED_MODEL = "milp"  # 可选: 'lp', 'milp'

    if VARS_PATH is None:
        # 模拟 B 题生产与设施排产问题: max 40*x1 + 30*x2 + 55*x3 - 120*y_open
        vars_df = pd.DataFrame([
            {"var_name": "Prod_A", "obj_coef": 40.0, "lb": 0.0, "ub": 50.0, "var_type": "integer"},
            {"var_name": "Prod_B", "obj_coef": 30.0, "lb": 0.0, "ub": 80.0, "var_type": "integer"},
            {"var_name": "Prod_C", "obj_coef": 55.0, "lb": 0.0, "ub": 40.0, "var_type": "integer"},
            {"var_name": "Open_Line2", "obj_coef": -120.0, "lb": 0.0, "ub": 1.0, "var_type": "binary"},
        ])
        cons_df = pd.DataFrame([
            {"constraint_name": "Raw_Material", "Prod_A": 2.0, "Prod_B": 1.5, "Prod_C": 3.0, "Open_Line2": 0.0, "sense": "<=", "rhs": 160.0},
            {"constraint_name": "Machine_Hours", "Prod_A": 1.0, "Prod_B": 2.0, "Prod_C": 1.5, "Open_Line2": -40.0, "sense": "<=", "rhs": 90.0},
            {"constraint_name": "Min_Order_C", "Prod_A": 0.0, "Prod_B": 0.0, "Prod_C": 1.0, "Open_Line2": 0.0, "sense": ">=", "rhs": 10.0},
        ])

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            vars_df.to_csv(tmp_path / "variables.csv", index=False)
            cons_df.to_csv(tmp_path / "constraints.csv", index=False)

            # 1. LP 松弛界对照
            r_lp = MCMProgrammingBaseline(
                variables_data=tmp_path / "variables.csv",
                constraints_data=tmp_path / "constraints.csv",
                sense="max",
                model_type="lp",
                lp_relax=True,
                run_name="lp_relax",
                output_dir=tmp_path / "outputs",
            ).run()
            print("[✓] LP 松弛界最优目标:", r_lp.model_diagnostics["optimal_objective"])
            print(r_lp.shadow_prices_df.round(4).to_string(index=False))

            # 2. MILP 混合整数精确解
            r_milp = MCMProgrammingBaseline(
                variables_data=tmp_path / "variables.csv",
                constraints_data=tmp_path / "constraints.csv",
                sense="max",
                model_type="milp",
                output_dir=tmp_path / "outputs",
            ).run()
            print("\n[✓] MILP 精确解最优目标:", r_milp.model_diagnostics["optimal_objective"])
            print(r_milp.decisions_df.round(4).to_string(index=False))
            print("\n[预览] 约束松弛与瓶颈分析:")
            print(r_milp.constraints_slack_df.round(4).to_string(index=False))
    else:
        runner = MCMProgrammingBaseline(
            variables_data=VARS_PATH,
            constraints_data=CONS_PATH,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/programming",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
