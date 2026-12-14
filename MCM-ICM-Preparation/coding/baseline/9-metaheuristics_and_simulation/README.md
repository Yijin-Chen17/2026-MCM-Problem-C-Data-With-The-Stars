# 09 - 元启发式优化与蒙特卡洛仿真基准模型 (Metaheuristics & Monte Carlo)

本模块面向 B 题**大规模非线性/排列组合优化**（`'ga'`、`'pso'`、`'sa'`）以及**参数不确定性风险传播与敏感性仿真**（`'monte_carlo'`）。

---

## 一、 快速调用示例

### 1. 元启发式优化 (`'ga'` / `'pso'` / `'sa'`)
```python
runner_ga = MCMMetaheuristicSimulationBaseline(
    model_type="ga",                     # 'ga', 'pso', 'sa'
    objective_fn=lambda x: (x[0] - 3)**2 + (x[1] - 2)**2,
    constraints_fn=lambda x: [x[0] + x[1] - 4.0],   # 约定 <= 0 为满足约束
    bounds=[(0.0, 5.0), (0.0, 5.0)],
    var_names=["x1", "x2"],
    n_seeds=3,                           # 多种子稳健验证
    output_dir="outputs/meta",
).run()
```

### 2. 蒙特卡洛不确定性仿真 (`'monte_carlo'`)
```python
runner_mc = MCMMetaheuristicSimulationBaseline(
    model_type="monte_carlo",
    params_data="data/param_distributions.csv",     # param_name, dist_type, param1, param2, param3
    eval_fn=lambda p: {"Profit": p["Demand"] * (p["Price"] - p["Unit_Cost"]) - 500.0},
    n_simulations=1000,
    sampling_method="lhs",               # 'iid' 或 'lhs' (拉丁超立方)
    output_dir="outputs/meta",
).run()
```

---

## 二、 落盘文件清单 (`<output_dir>/<run_name>/`)

* **优化模式 (`'ga'` / `'pso'` / `'sa'`)**：
  1. **`best_solution.csv`**：最优决策变量向量。
  2. **`analysis/convergence_history.csv`**：每代最优值、均值、标准差与可行解比例（SA 含温度）。
  3. **`analysis/seed_summary.csv`**（`n_seeds > 1` 时生成）：多种子求解目标与耗时对比。
* **仿真模式 (`'monte_carlo'`)**：
  1. **`simulation_trials.csv`**：全量采样输入与仿真输出响应表。
  2. **`analysis/outcome_quantiles.csv`**：均值、标准差、蒙特卡洛标准误 $\widehat{SE}$、95% 置信区间与 `p05~p95` 分位数。
  3. **`analysis/param_sensitivity.csv`**：各输入参数与输出的 Spearman 秩相关敏感性排序。
* **通用双总账**：**`run_manifest.json`** + **`run_report.md`**。
