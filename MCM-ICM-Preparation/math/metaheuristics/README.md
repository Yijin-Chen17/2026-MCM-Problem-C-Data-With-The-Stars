# 元启发式算法 / Metaheuristic Algorithms

用于搜索空间复杂、目标非凸/不连续、梯度不可得或含离散变量的问题。元启发式通常寻找高质量近似解，但不保证全局最优；应固定计算预算、重复随机运行，并与精确算法或简单基准比较。

## 方法索引

| 方法 | 核心搜索机制 | 方法文档 |
|---|---|---|
| 粒子群优化（Particle Swarm Optimization, PSO） | 个体经验与群体经验协同更新位置 | [README](particle_swarm/README.md) |
| 遗传算法（Genetic Algorithm, GA） | 选择、交叉和变异迭代进化种群 | [README](genetic_algorithm/README.md) |
| 模拟退火（Simulated Annealing, SA） | 按温度概率接受较差邻域解 | [README](simulated_annealing/README.md) |

## 通用实践

- 明确编码、可行域、目标方向和约束处理方式。
- 采用多个随机种子重复实验，报告最佳值、中位数/离散程度、可行率和停止准则。
- 需要最优性证明或最优界时，优先考虑混合整数规划、分支定界等精确方法。
