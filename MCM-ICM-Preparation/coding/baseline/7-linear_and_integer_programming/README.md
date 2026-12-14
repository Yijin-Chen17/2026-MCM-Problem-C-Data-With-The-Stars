# 07 - 线性与混合整数精确规划基准模型 (LP / MILP Baseline)

本模块是 B 题运筹优化的核心精确解 Baseline（基于 SciPy HiGHS 求解器，无需商业许可证），同时支持 **CSV 表驱动**与 **Python 矩阵直传**，支持 `'lp'`（含松弛界与对偶影子价格）和 `'milp'`（混合整数与 0-1 规划）。

---

## 一、 快速调用示例

### 1. CSV 参数表驱动（推荐）
```python
# variables.csv 列: var_name, obj_coef, lb, ub, var_type (continuous/integer/binary)
# constraints.csv 列: <各变量名>, sense (<= / >= / ==), rhs, [constraint_name]

runner_milp = MCMProgrammingBaseline(
    variables_data="data/variables.csv",
    constraints_data="data/constraints.csv",
    sense="max",                        # 'min' 或 'max'
    model_type="milp",                  # 'lp' 或 'milp'
    output_dir="outputs/programming",   # 自动保存到 outputs/programming/milp/
).run()
```

### 2. 矩阵直传与 LP 松弛对比
```python
runner_lp = MCMProgrammingBaseline(
    c=[-40, -30],
    A_ub=[[2, 1.5], [1, 2]],
    b_ub=[160, 90],
    sense="min",
    model_type="lp",
    output_dir="outputs/programming",
).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `variables_data` | `str / Path / DataFrame` | `None` | 变量定义 CSV（与矩阵输入 `c` 二选一） |
| `constraints_data` | `str / Path / DataFrame` | `None` | 约束方程 CSV |
| `c, A_ub, b_ub, A_eq, b_eq` | `array-like` | `None` | 矩阵模式目标系数与线性约束 |
| `sense` | `str` | `'min'` | 优化方向 `'min'` 或 `'max'` |
| `model_type` | `str` | `'lp'` | `'lp'`（连续线性规划）或 `'milp'`（混合整数规划） |
| `lp_relax` | `bool` | `False` | `model_type='lp'` 遇到整数变量时是否做松弛求解（对照 Gap 用） |
| `sensitivity_delta` | `float` | `0.10` | 对关键约束右端项 RHS 执行 $\pm\delta$ 扰动分析 |
| `time_limit` | `float` | `None` | 求解器最大运行时间（秒） |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **`decisions.csv`**：`var_index`、`var_name`、`var_type`、`obj_coef`、`lb`、`ub`、`opt_value`、`obj_contribution`。
2. **`analysis/constraints_slack.csv`**：`constraint_name`、`sense`、`lhs_value`、`rhs_value`、`slack`、`utilization_ratio`、`is_binding`（紧约束即系统资源瓶颈）。
3. **`analysis/shadow_prices.csv`**（仅 `'lp'` 且求解成功时生成）：各约束的对偶影子价格 `shadow_price`。
4. **`analysis/rhs_sensitivity.csv`**：关键约束右端项 $\pm\delta$ 扰动下的可行性与目标变化量 `objective_delta`。
5. **`run_manifest.json`** + **`run_report.md`**：双总账（求解状态、最优目标值、耗时、MIP Gap、紧约束清单）。
