# 07 - 线性与混合整数精确规划指南 (GUIDE)

> 本文档面向 MCM/ICM 队员，阐述**为什么 B 题必须先建立 LP/MILP 精确规划基准再上启发式算法**，以及如何利用 `constraints_slack.csv`、`shadow_prices.csv` 和 `rhs_sensitivity.csv` 完成美赛论文的瓶颈分析与敏感性论证。

---

## 一、 在 B 题中的战略定位：先精确、后启发式

在 B 题（调度、选址、资源分配、路径规划）中，直接盲写遗传算法/粒子群容易被评委质疑“无法证明离理论最优有多远”。正规的高水准建模路线是：
1. **第一步（LP 松弛界）**：用 `model_type='lp', lp_relax=True` 求出连续松弛最优界（最乐观下界/上界）。
2. **第二步（MILP 精确基准）**：用 `model_type='milp'` 在中小规模下求全局精确最优解，量化与 LP 松弛界的 **Integrality Gap**。
3. **第三步（瓶颈与敏感性挖掘）**：直接利用本模块输出的三张分析表写政策洞察；若问题规模太大或存在非线性约束，再用后续元启发式算法求解，并以本基准作为对照标尺。

---

## 二、 核心分析表解读规范

1. **紧约束与瓶颈识别 (`analysis/constraints_slack.csv`)**：
   * `is_binding=True`（即 `slack ≈ 0`、`utilization_ratio = 1.0`）的约束就是限制系统绩效的**核心瓶颈资源**。
   * `slack > 0` 的约束说明该资源尚有富余，继续追加预算也不会立刻提升目标值。
2. **影子价格 (`analysis/shadow_prices.csv`，仅 LP)**：
   * 影子价格表示**该约束右端限额 $b_i$ 每放宽 1 个单位，最优目标值的边际变化量**。
   * 例如最大化利润问题中，`Machine_Hours` 的 `shadow_price = 18.5`，意味着每多增加 1 小时机器工时，最大利润可提高 `18.5` 元——这直接决定了在什么价格以内扩产划算！
3. **RHS 瓶颈敏感性分析 (`analysis/rhs_sensitivity.csv`)**：
   * 当模型包含整数/0-1 变量（`milp`）时不存在经典连续对偶影子价格，此时通过 `rhs_sensitivity.csv` 对紧约束做 $\pm 10\%$ 扰动重求，同样可以量化资源增减带来的收益弹性与可行域边界。

---

## 三、 论文写作模板 (English / LaTeX)

```latex
\subsection{Exact Optimization Baseline: Mixed-Integer Linear Programming}
To establish an exact optimality benchmark prior to introducing large-scale heuristic solvers, we formulate the resource allocation and facility activation problem as a Mixed-Integer Linear Program (MILP) solved via the HiGHS branch-and-cut engine:

\begin{equation}
    \max_{\mathbf{x}, \mathbf{y}} \mathbf{c}^\top \mathbf{x} + \mathbf{d}^\top \mathbf{y} \quad \text{s.t.} \quad A\mathbf{x} + B\mathbf{y} \le \mathbf{b}, \quad \mathbf{x} \ge 0, \quad \mathbf{y} \in \{0, 1\}^m
\end{equation}
```

> **瓶颈与灵敏度论述段落**：
> "The exact MILP solver attains global optimality ($\text{MIP Gap} = 0.0\%$) within 0.05 seconds. Slack diagnostics reveal that `Raw_Material` and `Machine_Hours` are strictly binding constraints ($\text{slack} = 0$), acting as primary systemic bottlenecks. Further RHS perturbation sensitivity ($\pm 10\%$) demonstrates that relaxing `Machine_Hours` by $10\%$ yields a disproportionately higher objective gain compared to non-binding constraints, providing quantitative guidance for capacity expansion."
