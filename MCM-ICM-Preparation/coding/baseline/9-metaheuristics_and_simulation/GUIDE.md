# 09 - 元启发式优化与蒙特卡洛仿真指南 (GUIDE)

> 本文档面向 MCM/ICM 队员，说明**遗传算法（GA）、粒子群（PSO）、模拟退火（SA）与蒙特卡洛仿真（Monte Carlo）**在 B 题中的协同角色、核心参数与论文汇报规范。

---

## 一、 何时从 07 精确规划切换到 09 元启发式？

1. 当目标函数或约束包含**非线性项**（如乘积、三角函数、分段惩罚）、**非光滑不可微黑盒仿真**，或排列组合规模过大（如 TSP/VRP）导致 `LP/MILP` 无法直接线性建模或求解超时；
2. 先用 `07` 在小规模或松弛假设下给出基准界，再用 `09` 求解完整问题，并开启 `n_seeds >= 3` 汇报多种子统计稳健性。

---

## 二、 四种算法的定位与原理

* **遗传算法 (`'ga'`)**：通过锦标赛选择、交叉与变异演化种群；同时支持混合向量（连续/整数/0-1）与**排列编码（`encoding='permutation'`，OX 交叉 + 交换/逆序变异）**，可直接处理路径顺序问题。
* **粒子群 (`'pso'`)**：维护个体最优 $\mathbf{p}_i$ 与全局最优 $\mathbf{g}$，采用线性递减惯性权重 $\omega \in [0.4, 0.9]$ 更新速度与位置，连续高维搜索收敛速度快。
* **模拟退火 (`'sa'`)**：依据 Metropolis 准则 $P=\exp(-\Delta E / T)$ 以一定概率接受较差解跳出局部极值，随温度几何衰减 $T_{k+1} = \alpha T_k$ 逐步收敛。
* **蒙特卡洛 (`'monte_carlo'`)**：从先验分布（正态/均匀/三角/对数正态/离散选择）独立抽样或拉丁超立方（LHS）抽样 $N$ 次，传播不确定性，输出估计标准误 $\widehat{SE} = s / \sqrt{N}$ 与 `p05~p95` 风险区间，并用 Spearman 秩相关锁定核心敏感参数。

---

## 三、 论文写作模板 (English / LaTeX)

> **元启发式求解与收敛论述**：
> "Due to the non-convex objective and combinatorial constraints, exact linear solvers become intractable at full scale. We deploy a Genetic Algorithm (GA) with elitism preservation across 5 independent random seeds. As illustrated by the convergence trajectory, the penalized objective stabilizes rapidly within 60 generations while maintaining $100\%$ constraint feasibility, exhibiting a narrow inter-seed variance."
>
> **蒙特卡洛风险与全局敏感性论述**：
> "To propagate parameter uncertainty across input assumptions, we perform $N = 1000$ Latin Hypercube Monte Carlo simulations. The resulting empirical distribution yields an expected profit of $\hat{\mu}$ ($\widehat{SE} = \dots$) with a $90\%$ risk interval spanning $[P_5, P_{95}]$. Global Spearman rank correlation diagnostics identify `Demand` and `Unit_Cost` as the dominant uncertainty drivers."
