"""
MCM/ICM Baseline Series: 09 - Metaheuristics & Monte Carlo Simulation (纯数据处理与求解/仿真产出)

核心职责（已剥离绘图、LaTeX 与下游通用评估，独立单文件设计）：
1. 支持单次选择一种算法：
   - 优化类: 'ga' (遗传算法，支持连续/整数/二进制向量与 permutation 排列编码),
             'pso' (粒子群优化),
             'sa' (模拟退火，支持向量与排列邻域)
   - 仿真类: 'monte_carlo' (蒙特卡洛不确定性传播与全局参数敏感性分析，支持 IID 与拉丁超立方 LHS 抽样)
2. 无缝衔接 07 规划输入：支持直接传入 variables_data / constraints_data CSV，或自定义 Python 目标与约束函数；
3. 支持优化类 n_seeds 多种子稳健重复实验，输出收敛轨迹 convergence_history.csv 与多种子统计 seed_summary.csv；
4. 仿真类严格按蒙特卡洛理论计算标准误 SE = s / sqrt(N)、均值 95% 置信区间、分位数边界与 Spearman 全局敏感性排序；
5. 统一输出主结果表 (best_solution.csv / simulation_trials.csv)、analysis/*.csv 与双总账 (run_manifest.json + run_report.md)。
"""

import json
import time
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd
import scipy.stats as stats
from scipy.stats import qmc


class MCMMetaheuristicSimulationBaseline:
    """
    元启发式优化与蒙特卡洛仿真基准流水线
    """

    OPTIMIZER_FAMILIES = {"ga", "pso", "sa"}
    SIMULATION_FAMILIES = {"monte_carlo"}
    MODEL_FAMILIES = OPTIMIZER_FAMILIES | SIMULATION_FAMILIES

    def __init__(
        self,
        model_type: str = "ga",                   # 'ga', 'pso', 'sa', 'monte_carlo'
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
        random_state: int = 42,
        # --- 优化类参数 ('ga', 'pso', 'sa') ---
        objective_fn: Optional[Callable[[np.ndarray], float]] = None,
        constraints_fn: Optional[Callable[[np.ndarray], Sequence[float]]] = None,
        variables_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        constraints_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        bounds: Optional[Sequence[Tuple[float, float]]] = None,
        var_names: Optional[List[str]] = None,
        var_types: Optional[List[str]] = None,    # 'continuous', 'integer', 'binary'
        sense: str = "min",                       # 'min' 或 'max'
        encoding: str = "vector",                 # 'vector' 或 'permutation'
        n_items: Optional[int] = None,            # encoding='permutation' 时排列元素个数
        pop_size: int = 40,                       # GA 种群规模 / PSO 粒子数
        n_iterations: int = 120,                  # 最大迭代代数 / SA 温度步数
        crossover_rate: float = 0.8,              # GA 交叉率
        mutation_rate: float = 0.15,              # GA 变异率
        sa_initial_temp: float = 100.0,           # SA 初始温度
        sa_cooling_rate: float = 0.95,            # SA 降温系数
        sa_steps_per_temp: int = 20,              # SA 每个温度下邻域尝试次数
        penalty_weight: float = 1e4,              # 约束违反罚函数系数
        n_seeds: int = 1,                         # >1 时做多种子重复稳健性实验
        # --- 仿真类参数 ('monte_carlo') ---
        params_data: Optional[Union[str, Path, pd.DataFrame, Dict[str, Dict[str, Any]]]] = None,
        eval_fn: Optional[Callable[[Dict[str, Any]], Union[float, Dict[str, float]]]] = None,
        n_simulations: int = 1000,
        sampling_method: str = "iid",             # 'iid' 或 'lhs' (拉丁超立方)
    ):
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，可选为: {sorted(self.MODEL_FAMILIES)}")

        self.model_type = model_clean
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type
        self.random_state = int(random_state)

        # 优化参数
        self.objective_fn = objective_fn
        self.constraints_fn = constraints_fn
        self.sense = sense.lower()
        if self.sense not in {"min", "max"}:
            raise ValueError("sense 仅支持 'min' 或 'max'。")
        self.encoding = encoding.lower()
        if self.encoding not in {"vector", "permutation"}:
            raise ValueError("encoding 仅支持 'vector' 或 'permutation'。")
        self.n_items = n_items
        self.pop_size = int(pop_size)
        self.n_iterations = int(n_iterations)
        self.crossover_rate = float(crossover_rate)
        self.mutation_rate = float(mutation_rate)
        self.sa_initial_temp = float(sa_initial_temp)
        self.sa_cooling_rate = float(sa_cooling_rate)
        self.sa_steps_per_temp = int(sa_steps_per_temp)
        self.penalty_weight = float(penalty_weight)
        self.n_seeds = max(1, int(n_seeds))

        # 仿真参数
        self.eval_fn = eval_fn
        self.n_simulations = int(n_simulations)
        self.sampling_method = sampling_method.lower()
        if self.sampling_method not in {"iid", "lhs"}:
            raise ValueError("sampling_method 仅支持 'iid' 或 'lhs'。")

        self.input_sources: Dict[str, Optional[str]] = {}
        self.audit_report: Dict[str, Any] = {"advisories": []}

        # 解析任务输入并审查
        self.var_names: List[str] = []
        self.var_types: List[str] = []
        self.lb: np.ndarray = np.array([], dtype=float)
        self.ub: np.ndarray = np.array([], dtype=float)
        self.param_specs: List[Dict[str, Any]] = []

        if self.model_type in self.OPTIMIZER_FAMILIES:
            self._prepare_optimization_inputs(variables_data, constraints_data, bounds, var_names, var_types)
        else:
            self._prepare_simulation_inputs(params_data)

        # 结果容器
        self.main_result_df: Optional[pd.DataFrame] = None
        self.convergence_df: Optional[pd.DataFrame] = None
        self.seed_summary_df: Optional[pd.DataFrame] = None
        self.outcome_quantiles_df: Optional[pd.DataFrame] = None
        self.param_sensitivity_df: Optional[pd.DataFrame] = None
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

    def _advise(self, code: str, msg: str, hint: str):
        self.audit_report["advisories"].append({"code": code, "message": msg, "suggestion": hint})
        warnings.warn(f"[启发式/仿真审查提示 | {code}] {msg} 建议: {hint}", UserWarning, stacklevel=3)

    def _prepare_optimization_inputs(
        self,
        variables_data: Optional[Union[str, Path, pd.DataFrame]],
        constraints_data: Optional[Union[str, Path, pd.DataFrame]],
        bounds: Optional[Sequence[Tuple[float, float]]],
        var_names: Optional[List[str]],
        var_types: Optional[List[str]],
    ):
        if self.encoding == "permutation":
            if self.model_type == "pso":
                raise ValueError("[审查拦截] PSO 为连续/向量位置更新算法，不支持 encoding='permutation'；请改用 'ga' 或 'sa'。")
            if self.objective_fn is None:
                raise ValueError("[审查拦截] encoding='permutation' 必须传入 objective_fn(perm)。")
            dim = self.n_items or (len(var_names) if var_names else None) or (len(bounds) if bounds else None)
            if not dim or dim < 2:
                raise ValueError("[审查拦截] encoding='permutation' 必须通过 n_items 指定排列长度 (>= 2)。")
            self.var_names = list(var_names) if var_names else [f"pos_{i}" for i in range(dim)]
            self.var_types = ["permutation"] * dim
            self.lb = np.zeros(dim, dtype=float)
            self.ub = np.full(dim, dim - 1, dtype=float)
            self.input_sources["mode"] = "Permutation Callable"
            return

        # Vector encoding
        linear_c: Optional[np.ndarray] = None
        if variables_data is not None:
            vdf, vsrc = self._load_table(variables_data, "variables_data")
            self.input_sources["variables"] = vsrc
            for req in ("var_name", "lb", "ub"):
                if req not in vdf.columns:
                    raise KeyError(f"[variables_data] 缺少列 '{req}'。")
            self.var_names = [str(x) for x in vdf["var_name"]]
            self.lb = pd.to_numeric(vdf["lb"], errors="raise").to_numpy(dtype=float)
            self.ub = pd.to_numeric(vdf["ub"], errors="raise").to_numpy(dtype=float)
            if "var_type" in vdf.columns:
                self.var_types = [str(t).strip().lower() for t in vdf["var_type"].fillna("continuous")]
            else:
                self.var_types = ["continuous"] * len(self.var_names)
            if "obj_coef" in vdf.columns and self.objective_fn is None:
                linear_c = pd.to_numeric(vdf["obj_coef"], errors="raise").to_numpy(dtype=float)
                self.objective_fn = lambda x, _c=linear_c: float(np.dot(_c, x))
        elif bounds is not None:
            self.input_sources["mode"] = "Callable + Bounds"
            self.lb = np.array([float(b[0]) for b in bounds], dtype=float)
            self.ub = np.array([float(b[1]) for b in bounds], dtype=float)
            n = len(self.lb)
            self.var_names = list(var_names) if var_names else [f"x_{i + 1}" for i in range(n)]
            self.var_types = [t.lower() for t in var_types] if var_types else ["continuous"] * n
        else:
            raise ValueError("[审查拦截] 向量优化必须提供 bounds 或 variables_data。")

        if np.any(np.isnan(self.lb)) or np.any(np.isinf(self.lb)) or np.any(np.isnan(self.ub)) or np.any(np.isinf(self.ub)):
            raise ValueError("[审查拦截] 元启发式搜索需要有限的变量上下界 (lb, ub)，不能包含 NaN 或 ±Inf。")
        if np.any(self.lb > self.ub):
            raise ValueError("[审查拦截] 存在变量下界 lb > 上界 ub。")
        if self.objective_fn is None:
            raise ValueError("[审查拦截] 未提供 objective_fn（且 variables_data 中无 obj_coef）。")

        if constraints_data is not None and self.constraints_fn is None:
            cdf, csrc = self._load_table(constraints_data, "constraints_data")
            self.input_sources["constraints"] = csrc
            missing_v = [v for v in self.var_names if v not in cdf.columns]
            if missing_v:
                raise KeyError(f"[constraints_data] 缺少变量列: {missing_v}")
            A_mat = cdf[self.var_names].to_numpy(dtype=float)
            senses = [str(s).strip() for s in cdf["sense"]]
            rhs_arr = pd.to_numeric(cdf["rhs"], errors="raise").to_numpy(dtype=float)

            def _csv_constraints(x: np.ndarray) -> List[float]:
                lhs = A_mat @ x
                viols = []
                for idx, s in enumerate(senses):
                    if s in {"<=", "le"}:
                        viols.append(float(lhs[idx] - rhs_arr[idx]))
                    elif s in {">=", "ge"}:
                        viols.append(float(rhs_arr[idx] - lhs[idx]))
                    else:
                        viols.append(float(abs(lhs[idx] - rhs_arr[idx]) - 1e-6))
                return viols

            self.constraints_fn = _csv_constraints

        if self.n_seeds == 1:
            self._advise(
                "SINGLE_SEED_METAHEURISTIC",
                "当前 n_seeds=1，元启发式存在随机性。",
                "正式实验建议设置 n_seeds >= 3，以汇报多种子均值与最优稳健性。",
            )

    def _prepare_simulation_inputs(
        self,
        params_data: Optional[Union[str, Path, pd.DataFrame, Dict[str, Dict[str, Any]]]],
    ):
        if params_data is None:
            raise ValueError("[审查拦截] model_type='monte_carlo' 必须提供 params_data。")
        if self.eval_fn is None:
            raise ValueError("[审查拦截] model_type='monte_carlo' 必须提供 eval_fn(params_dict)。")
        if self.n_simulations < 10:
            raise ValueError("[审查拦截] n_simulations 至少应 >= 10。")

        if isinstance(params_data, dict):
            self.input_sources["params"] = "In-Memory Dict"
            for pname, cfg in params_data.items():
                self.param_specs.append({"param_name": str(pname), **cfg})
        else:
            pdf, psrc = self._load_table(params_data, "params_data")
            self.input_sources["params"] = psrc
            for req in ("param_name", "dist_type", "param1"):
                if req not in pdf.columns:
                    raise KeyError(f"[params_data] 缺少必要列 '{req}'。")
            for _, row in pdf.iterrows():
                spec: Dict[str, Any] = {
                    "param_name": str(row["param_name"]),
                    "dist_type": str(row["dist_type"]).strip().lower(),
                    "param1": row["param1"],
                    "param2": row["param2"] if "param2" in pdf.columns else None,
                    "param3": row["param3"] if "param3" in pdf.columns else None,
                }
                self.param_specs.append(spec)

        if not self.param_specs:
            raise ValueError("[审查拦截] params_data 未包含任何参数定义。")

        if self.n_simulations < 200:
            self._advise(
                "SMALL_MONTE_CARLO_SAMPLE",
                f"模拟次数 n_simulations={self.n_simulations} 偏少，蒙特卡洛标准误 (O(N^-0.5)) 较大。",
                "正式评估建议设置 n_simulations >= 1000 或启用 sampling_method='lhs'。",
            )

    # ==========================================================================
    # 优化核心引擎 (GA / PSO / SA)
    # ==========================================================================

    def _repair_vector(self, x: np.ndarray) -> np.ndarray:
        arr = np.clip(x, self.lb, self.ub)
        for i, vt in enumerate(self.var_types):
            if vt in {"integer", "int", "binary", "bin"}:
                arr[i] = np.round(arr[i])
        return np.clip(arr, self.lb, self.ub)

    def _evaluate_candidate(self, x: np.ndarray) -> Tuple[float, float, float, bool]:
        """返回 (内部最小化适应度, 原始目标值, 总约束违反量, 是否可行)。"""
        obj = float(self.objective_fn(x))
        viol = 0.0
        if self.constraints_fn is not None:
            v_arr = np.asarray(self.constraints_fn(x), dtype=float).ravel()
            viol = float(np.sum(np.maximum(v_arr, 0.0)))
        feasible = viol <= 1e-7
        base_min = obj if self.sense == "min" else -obj
        fitness = base_min + self.penalty_weight * viol
        return fitness, obj, viol, feasible

    def _run_ga_single(self, seed: int) -> Tuple[np.ndarray, float, bool, List[Dict[str, Any]]]:
        rng = np.random.default_rng(seed)
        dim = len(self.var_names)

        if self.encoding == "permutation":
            pop = np.array([rng.permutation(dim) for _ in range(self.pop_size)])
        else:
            pop = np.array([
                self._repair_vector(rng.uniform(self.lb, self.ub))
                for _ in range(self.pop_size)
            ])

        history = []
        best_x = pop[0].copy()
        best_fit = float("inf")
        best_obj = float("nan")
        best_feas = False

        for it in range(1, self.n_iterations + 1):
            evals = [self._evaluate_candidate(ind) for ind in pop]
            fits = np.array([e[0] for e in evals])
            objs = np.array([e[1] for e in evals])
            feas = np.array([e[3] for e in evals])

            idx_min = int(np.argmin(fits))
            if fits[idx_min] < best_fit:
                best_fit = float(fits[idx_min])
                best_obj = float(objs[idx_min])
                best_feas = bool(feas[idx_min])
                best_x = pop[idx_min].copy()

            feas_objs = objs[feas]
            history.append({
                "iteration": it,
                "best_objective": best_obj,
                "mean_objective": float(np.mean(feas_objs)) if len(feas_objs) > 0 else float(np.mean(objs)),
                "std_objective": float(np.std(feas_objs)) if len(feas_objs) > 0 else float(np.std(objs)),
                "feasible_ratio": float(np.mean(feas)),
            })

            # 精英保留 + 锦标赛选择 + 交叉变异
            elite_n = min(2, self.pop_size)
            elite_idx = np.argsort(fits)[:elite_n]
            new_pop = [pop[i].copy() for i in elite_idx]

            def _select() -> np.ndarray:
                cand = rng.integers(0, self.pop_size, size=min(3, self.pop_size))
                return pop[cand[int(np.argmin(fits[cand]))]].copy()

            while len(new_pop) < self.pop_size:
                p1, p2 = _select(), _select()
                if self.encoding == "permutation":
                    if rng.random() < self.crossover_rate and dim >= 2:
                        a, b = sorted(rng.choice(dim, size=2, replace=False))
                        child = np.full(dim, -1, dtype=int)
                        child[a:b + 1] = p1[a:b + 1]
                        fill_vals = [v for v in p2 if v not in child]
                        pos = 0
                        for i in range(dim):
                            if child[i] == -1:
                                child[i] = fill_vals[pos]
                                pos += 1
                    else:
                        child = p1.copy()
                    if rng.random() < self.mutation_rate and dim >= 2:
                        i1, i2 = sorted(rng.choice(dim, size=2, replace=False))
                        if rng.random() < 0.5:
                            child[i1], child[i2] = child[i2], child[i1]
                        else:
                            child[i1:i2 + 1] = child[i1:i2 + 1][::-1]
                else:
                    if rng.random() < self.crossover_rate:
                        alpha = rng.uniform(-0.2, 1.2, size=dim)
                        child = alpha * p1 + (1.0 - alpha) * p2
                    else:
                        child = p1.copy()
                    span = self.ub - self.lb
                    for j in range(dim):
                        if rng.random() < self.mutation_rate:
                            if self.var_types[j] in {"binary", "bin"}:
                                child[j] = 1.0 - round(child[j])
                            else:
                                child[j] += rng.normal(0.0, 0.1 * span[j])
                    child = self._repair_vector(child)
                new_pop.append(child)
            pop = np.array(new_pop[: self.pop_size])

        return best_x, best_obj, best_feas, history

    def _run_pso_single(self, seed: int) -> Tuple[np.ndarray, float, bool, List[Dict[str, Any]]]:
        rng = np.random.default_rng(seed)
        dim = len(self.var_names)
        span = self.ub - self.lb
        v_max = 0.2 * span

        pos = np.array([self._repair_vector(rng.uniform(self.lb, self.ub)) for _ in range(self.pop_size)])
        vel = rng.uniform(-v_max, v_max, size=(self.pop_size, dim))

        pbest_pos = pos.copy()
        evals0 = [self._evaluate_candidate(p) for p in pos]
        pbest_fit = np.array([e[0] for e in evals0])
        pbest_obj = np.array([e[1] for e in evals0])
        pbest_feas = np.array([e[3] for e in evals0])

        g_idx = int(np.argmin(pbest_fit))
        gbest_pos = pbest_pos[g_idx].copy()
        gbest_fit = float(pbest_fit[g_idx])
        gbest_obj = float(pbest_obj[g_idx])
        gbest_feas = bool(pbest_feas[g_idx])

        history = []
        c1, c2 = 1.5, 1.5
        for it in range(1, self.n_iterations + 1):
            w = 0.9 - 0.5 * (it / max(self.n_iterations, 1))
            r1 = rng.random((self.pop_size, dim))
            r2 = rng.random((self.pop_size, dim))
            vel = w * vel + c1 * r1 * (pbest_pos - pos) + c2 * r2 * (gbest_pos[None, :] - pos)
            vel = np.clip(vel, -v_max, v_max)
            pos = np.array([self._repair_vector(pos[i] + vel[i]) for i in range(self.pop_size)])

            evals = [self._evaluate_candidate(p) for p in pos]
            fits = np.array([e[0] for e in evals])
            objs = np.array([e[1] for e in evals])
            feas = np.array([e[3] for e in evals])

            improved = fits < pbest_fit
            pbest_pos[improved] = pos[improved]
            pbest_fit[improved] = fits[improved]

            cur_best = int(np.argmin(fits))
            if fits[cur_best] < gbest_fit:
                gbest_fit = float(fits[cur_best])
                gbest_obj = float(objs[cur_best])
                gbest_feas = bool(feas[cur_best])
                gbest_pos = pos[cur_best].copy()

            feas_objs = objs[feas]
            history.append({
                "iteration": it,
                "best_objective": gbest_obj,
                "mean_objective": float(np.mean(feas_objs)) if len(feas_objs) > 0 else float(np.mean(objs)),
                "std_objective": float(np.std(feas_objs)) if len(feas_objs) > 0 else float(np.std(objs)),
                "feasible_ratio": float(np.mean(feas)),
            })

        return gbest_pos, gbest_obj, gbest_feas, history

    def _run_sa_single(self, seed: int) -> Tuple[np.ndarray, float, bool, List[Dict[str, Any]]]:
        rng = np.random.default_rng(seed)
        dim = len(self.var_names)
        span = self.ub - self.lb

        cur_x = rng.permutation(dim) if self.encoding == "permutation" else self._repair_vector(rng.uniform(self.lb, self.ub))
        cur_fit, cur_obj, _, cur_feas = self._evaluate_candidate(cur_x)
        best_x, best_fit, best_obj, best_feas = cur_x.copy(), cur_fit, cur_obj, cur_feas

        temp = self.sa_initial_temp
        history = []

        for it in range(1, self.n_iterations + 1):
            step_objs = []
            step_feas = []
            for _ in range(self.sa_steps_per_temp):
                cand = cur_x.copy()
                if self.encoding == "permutation":
                    if dim >= 2:
                        i1, i2 = sorted(rng.choice(dim, size=2, replace=False))
                        if rng.random() < 0.5:
                            cand[i1], cand[i2] = cand[i2], cand[i1]
                        else:
                            cand[i1:i2 + 1] = cand[i1:i2 + 1][::-1]
                else:
                    j = int(rng.integers(0, dim))
                    if self.var_types[j] in {"binary", "bin"}:
                        cand[j] = 1.0 - round(cand[j])
                    else:
                        scale = max(temp / max(self.sa_initial_temp, 1e-6), 0.05)
                        cand[j] += rng.normal(0.0, 0.25 * scale * span[j])
                    cand = self._repair_vector(cand)

                c_fit, c_obj, _, c_feas = self._evaluate_candidate(cand)
                delta = c_fit - cur_fit
                if delta <= 0 or rng.random() < np.exp(-np.clip(delta / max(temp, 1e-9), 0, 50)):
                    cur_x, cur_fit, cur_obj, cur_feas = cand, c_fit, c_obj, c_feas
                    if cur_fit < best_fit:
                        best_x, best_fit, best_obj, best_feas = cur_x.copy(), cur_fit, cur_obj, cur_feas
                step_objs.append(cur_obj)
                step_feas.append(cur_feas)

            history.append({
                "iteration": it,
                "temperature": round(temp, 6),
                "best_objective": best_obj,
                "mean_objective": float(np.mean(step_objs)),
                "std_objective": float(np.std(step_objs)),
                "feasible_ratio": float(np.mean(step_feas)),
            })
            temp *= self.sa_cooling_rate

        return best_x, best_obj, best_feas, history

    def _fit_optimization(self):
        t_start = time.perf_counter()
        runner_fn = {"ga": self._run_ga_single, "pso": self._run_pso_single, "sa": self._run_sa_single}[self.model_type]

        seed_rows = []
        best_overall_x = None
        best_overall_fit = float("inf")
        best_overall_obj = float("nan")
        best_overall_feas = False
        best_history: List[Dict[str, Any]] = []

        for s_idx in range(self.n_seeds):
            seed = self.random_state + s_idx
            t0 = time.perf_counter()
            bx, bobj, bfeas, hist = runner_fn(seed)
            dt = time.perf_counter() - t0
            bfit, _, _, _ = self._evaluate_candidate(bx)
            seed_rows.append({
                "seed": seed,
                "best_objective": bobj,
                "is_feasible": bfeas,
                "solve_seconds": round(dt, 4),
            })
            if bfit < best_overall_fit:
                best_overall_fit = bfit
                best_overall_x = bx.copy()
                best_overall_obj = bobj
                best_overall_feas = bfeas
                best_history = hist

        self.main_result_df = pd.DataFrame({
            "var_index": np.arange(len(self.var_names)),
            "var_name": self.var_names,
            "var_type": self.var_types,
            "lb": self.lb,
            "ub": self.ub,
            "opt_value": best_overall_x,
        })
        self.convergence_df = pd.DataFrame(best_history)
        self.seed_summary_df = pd.DataFrame(seed_rows) if self.n_seeds > 1 else None

        seed_objs = np.array([r["best_objective"] for r in seed_rows], dtype=float)
        self.model_diagnostics = {
            "model_type": self.model_type,
            "sense": self.sense,
            "encoding": self.encoding,
            "n_variables": len(self.var_names),
            "n_iterations": self.n_iterations,
            "n_seeds": self.n_seeds,
            "best_objective": best_overall_obj,
            "is_feasible": best_overall_feas,
            "seed_mean_objective": round(float(np.mean(seed_objs)), 6),
            "seed_std_objective": round(float(np.std(seed_objs)), 6),
            "seed_feasible_rate": round(float(np.mean([r["is_feasible"] for r in seed_rows])), 4),
            "total_seconds": round(time.perf_counter() - t_start, 4),
        }

    # ==========================================================================
    # 蒙特卡洛仿真核心引擎
    # ==========================================================================

    def _sample_parameters(self) -> pd.DataFrame:
        rng = np.random.default_rng(self.random_state)
        n = self.n_simulations
        d = len(self.param_specs)

        if self.sampling_method == "lhs":
            sampler = qmc.LatinHypercube(d=d, seed=self.random_state)
            u_mat = np.clip(sampler.random(n=n), 1e-6, 1.0 - 1e-6)
        else:
            u_mat = np.clip(rng.random((n, d)), 1e-6, 1.0 - 1e-6)

        sampled: Dict[str, Any] = {}
        for j, spec in enumerate(self.param_specs):
            pname = spec["param_name"]
            dt = spec["dist_type"]
            u = u_mat[:, j]
            if dt == "normal":
                mu, sigma = float(spec["param1"]), float(spec["param2"])
                sampled[pname] = stats.norm.ppf(u, loc=mu, scale=max(sigma, 1e-12))
            elif dt == "uniform":
                low, high = float(spec["param1"]), float(spec["param2"])
                sampled[pname] = low + (high - low) * u
            elif dt == "triangular":
                left, mode, right = float(spec["param1"]), float(spec["param2"]), float(spec["param3"])
                c_rel = (mode - left) / max(right - left, 1e-12)
                sampled[pname] = stats.triang.ppf(u, c=np.clip(c_rel, 0.0, 1.0), loc=left, scale=max(right - left, 1e-12))
            elif dt == "lognormal":
                mu_log, sigma_log = float(spec["param1"]), float(spec["param2"])
                sampled[pname] = np.exp(stats.norm.ppf(u, loc=mu_log, scale=max(sigma_log, 1e-12)))
            elif dt == "choice":
                raw_c = spec["param1"]
                choices = raw_c if isinstance(raw_c, (list, tuple)) else [s.strip() for s in str(raw_c).replace(";", ",").split(",")]
                idx_arr = np.minimum((u * len(choices)).astype(int), len(choices) - 1)
                sampled[pname] = [choices[k] for k in idx_arr]
            else:
                raise ValueError(f"[审查拦截] 未知分布类型 '{dt}'（支持 normal / uniform / triangular / lognormal / choice）。")

        return pd.DataFrame(sampled)

    def _fit_monte_carlo(self):
        t0 = time.perf_counter()
        param_df = self._sample_parameters()
        param_cols = list(param_df.columns)

        outputs: List[Dict[str, float]] = []
        for row_dict in param_df.to_dict(orient="records"):
            res = self.eval_fn(row_dict)
            if isinstance(res, dict):
                outputs.append({str(k): float(v) for k, v in res.items()})
            else:
                outputs.append({"output": float(res)})

        out_df = pd.DataFrame(outputs)
        trials_df = pd.concat([param_df, out_df], axis=1)
        trials_df.insert(0, "trial_id", np.arange(1, len(trials_df) + 1))
        self.main_result_df = trials_df

        # 统计各输出响应指标的分位数与蒙特卡洛标准误
        metric_cols = list(out_df.columns)
        q_rows = []
        for mcol in metric_cols:
            vals = out_df[mcol].to_numpy(dtype=float)
            mean_v = float(np.mean(vals))
            std_v = float(np.std(vals, ddof=1)) if len(vals) > 1 else 0.0
            se_v = std_v / np.sqrt(len(vals))
            q_rows.append({
                "metric": mcol,
                "n_trials": len(vals),
                "mean": mean_v,
                "std": std_v,
                "mc_std_error": se_v,
                "ci95_mean_lower": mean_v - 1.96 * se_v,
                "ci95_mean_upper": mean_v + 1.96 * se_v,
                "p05": float(np.percentile(vals, 5)),
                "p25": float(np.percentile(vals, 25)),
                "median": float(np.percentile(vals, 50)),
                "p75": float(np.percentile(vals, 75)),
                "p95": float(np.percentile(vals, 95)),
                "min": float(np.min(vals)),
                "max": float(np.max(vals)),
            })
        self.outcome_quantiles_df = pd.DataFrame(q_rows)

        # 全局参数敏感性排序 (Spearman 秩相关)
        sens_rows = []
        num_params = [c for c in param_cols if pd.api.types.is_numeric_dtype(param_df[c])]
        for mcol in metric_cols:
            y_vals = out_df[mcol].to_numpy(dtype=float)
            tmp = []
            for pcol in num_params:
                x_vals = param_df[pcol].to_numpy(dtype=float)
                res_sp = stats.spearmanr(x_vals, y_vals)
                rho = 0.0 if np.isnan(res_sp.statistic) else float(res_sp.statistic)
                pval = 1.0 if np.isnan(res_sp.pvalue) else float(res_sp.pvalue)
                tmp.append({
                    "metric": mcol,
                    "param_name": pcol,
                    "spearman_rho": rho,
                    "p_value": pval,
                    "abs_spearman": abs(rho),
                })
            tmp_df = pd.DataFrame(tmp).sort_values(by="abs_spearman", ascending=False).reset_index(drop=True)
            tmp_df["rank"] = np.arange(1, len(tmp_df) + 1)
            sens_rows.append(tmp_df)

        self.param_sensitivity_df = pd.concat(sens_rows, ignore_index=True) if sens_rows else None
        self.model_diagnostics = {
            "model_type": "monte_carlo",
            "sampling_method": self.sampling_method,
            "n_simulations": self.n_simulations,
            "n_input_params": len(param_cols),
            "output_metrics": metric_cols,
            "top_sensitive_param": (
                str(self.param_sensitivity_df.iloc[0]["param_name"])
                if self.param_sensitivity_df is not None and not self.param_sensitivity_df.empty
                else None
            ),
            "total_seconds": round(time.perf_counter() - t0, 4),
        }

    def fit(self) -> "MCMMetaheuristicSimulationBaseline":
        if self.model_type in self.OPTIMIZER_FAMILIES:
            self._fit_optimization()
        else:
            self._fit_monte_carlo()
        return self

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 元启发式/蒙特卡洛 Baseline 运行记录 ({self.model_type.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}` | **耗时**：`{diag.get('total_seconds')}s`",
        ]
        if self.model_type in self.OPTIMIZER_FAMILIES:
            lines.append(
                f"- **优化方向**：`{self.sense}` | **编码**：`{self.encoding}` | **最优目标**：`{diag['best_objective']}` | **可行**：`{diag['is_feasible']}`"
            )
        else:
            lines.append(
                f"- **抽样方式**：`{self.sampling_method}` | **模拟次数**：`{self.n_simulations}` | **最敏感参数**：`{diag.get('top_sensitive_param')}`"
            )

        lines.extend(["", "## 1. 输入审查提示", ""])
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部输入审查通过，无异常提示。")

        lines.extend(["", "## 2. 核心产物预览", ""])
        if self.model_type in self.OPTIMIZER_FAMILIES and self.main_result_df is not None:
            lines.append("| Variable | Type | Optimal Value |")
            lines.append("| :--- | :--- | ---: |")
            for _, r in self.main_result_df.head(10).iterrows():
                lines.append(f"| `{r['var_name']}` | `{r['var_type']}` | {r['opt_value']:.4f} |")
        elif self.outcome_quantiles_df is not None:
            lines.append("| Metric | Mean ± MC_SE | p05 | Median | p95 |")
            lines.append("| :--- | :--- | ---: | ---: | ---: |")
            for _, r in self.outcome_quantiles_df.iterrows():
                lines.append(
                    f"| `{r['metric']}` | {r['mean']:.4f} ± {r['mc_std_error']:.4f} | {r['p05']:.4f} | {r['median']:.4f} | {r['p95']:.4f} |"
                )

        lines.extend(["", "## 3. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMMetaheuristicSimulationBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMMetaheuristicSimulationBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMMetaheuristicSimulationBaseline._sanitize_json(v) for v in obj.tolist()]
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
        if self.model_type in self.OPTIMIZER_FAMILIES:
            main_path = run_dir / "best_solution.csv"
            conv_path = analysis_dir / "convergence_history.csv"
            self.main_result_df.to_csv(main_path, index=False, encoding="utf-8")
            self.convergence_df.to_csv(conv_path, index=False, encoding="utf-8")
            paths["best_solution"] = str(main_path)
            paths["convergence_history"] = str(conv_path)
            if self.seed_summary_df is not None:
                seed_path = analysis_dir / "seed_summary.csv"
                self.seed_summary_df.to_csv(seed_path, index=False, encoding="utf-8")
                paths["seed_summary"] = str(seed_path)
        else:
            main_path = run_dir / "simulation_trials.csv"
            quant_path = analysis_dir / "outcome_quantiles.csv"
            self.main_result_df.to_csv(main_path, index=False, encoding="utf-8")
            self.outcome_quantiles_df.to_csv(quant_path, index=False, encoding="utf-8")
            paths["simulation_trials"] = str(main_path)
            paths["outcome_quantiles"] = str(quant_path)
            if self.param_sensitivity_df is not None:
                sens_path = analysis_dir / "param_sensitivity.csv"
                self.param_sensitivity_df.to_csv(sens_path, index=False, encoding="utf-8")
                paths["param_sensitivity"] = str(sens_path)

        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"
        paths["manifest"] = str(manifest_path)
        paths["run_report"] = str(report_path)

        manifest = {
            "run_info": {
                "baseline_family": "metaheuristics_and_simulation",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "random_state": self.random_state,
            },
            "input_sources": self.input_sources,
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMMetaheuristicSimulationBaseline":
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)

        # 1. 元启发式非线性约束优化演示 (GA / PSO)
        def nonlinear_obj(x):
            return (x[0] - 3.0) ** 2 + (x[1] - 2.0) ** 2 + 0.5 * np.sin(x[0] * x[1])

        def linear_cons(x):
            return [x[0] + x[1] - 4.0]  # x0 + x1 <= 4.0

        r_ga = MCMMetaheuristicSimulationBaseline(
            model_type="ga",
            objective_fn=nonlinear_obj,
            constraints_fn=linear_cons,
            bounds=[(0.0, 5.0), (0.0, 5.0)],
            var_names=["x1", "x2"],
            n_seeds=3,
            n_iterations=60,
            output_dir=tmp_path / "outputs",
        ).run()
        print("[✓] GA 演示最优目标:", r_ga.model_diagnostics["best_objective"])
        print(r_ga.main_result_df.round(4).to_string(index=False))

        # 2. 蒙特卡洛不确定性仿真演示
        params_cfg = pd.DataFrame([
            {"param_name": "Demand", "dist_type": "normal", "param1": 100.0, "param2": 15.0, "param3": np.nan},
            {"param_name": "Unit_Cost", "dist_type": "triangular", "param1": 18.0, "param2": 20.0, "param3": 25.0},
            {"param_name": "Price", "dist_type": "uniform", "param1": 32.0, "param2": 38.0, "param3": np.nan},
        ])
        r_mc = MCMMetaheuristicSimulationBaseline(
            model_type="monte_carlo",
            params_data=params_cfg,
            eval_fn=lambda p: {"Profit": p["Demand"] * (p["Price"] - p["Unit_Cost"]) - 500.0},
            n_simulations=1000,
            sampling_method="lhs",
            output_dir=tmp_path / "outputs",
        ).run()
        print("\n[✓] Monte Carlo 仿真分位数与敏感性：")
        print(r_mc.outcome_quantiles_df.round(2).to_string(index=False))
        print(r_mc.param_sensitivity_df.round(4).to_string(index=False))
