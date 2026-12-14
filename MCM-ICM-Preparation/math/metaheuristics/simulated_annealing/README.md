# 模拟退火（Simulated Annealing, SA）

## 应用场景

用于组合优化或非凸问题，特别是具有自然邻域操作（如交换两个路径节点、改变排程位置）的搜索空间。算法通过偶尔接受较差解来跳出局部最优。

## 优势与局限

- **优势**：实现简单、内存需求低；不要求梯度；接受劣解机制有助于离开局部最优。
- **局限**：降温过快容易停在次优解，过慢则计算时间很长；效果依赖邻域和温度计划；有限时间运行不提供全局最优保证。

## Metropolis 接受准则与 notation

设当前解为 $\mathbf{x}$，从其邻域生成候选解 $\mathbf{x}'$。对于最小化目标 $E(\mathbf{x})$，定义变化量 $\Delta E=E(\mathbf{x}')-E(\mathbf{x})$。若 $\Delta E\le0$，接受新解；若 $\Delta E>0$，以概率

$$P(\text{accept }\mathbf{x}')=\exp\left(-\frac{\Delta E}{T}\right)$$

接受，其中 $T>0$ 是当前温度。给定 $T$ 时，对能量较高的候选解仍保留非零接受概率；温度逐渐降低后，接受劣解的概率随之减小。常见流程为：初始化解和温度 $T_0$，在每一温度下进行若干邻域尝试，再按冷却规则更新温度（例如 $T_{k+1}=\alpha T_k$，$0<\alpha<1$），直到达到终止温度或迭代预算。

该接受公式来自 Boltzmann 分布的 Metropolis 机制，但实际有限步算法是否接近全局最优取决于冷却速度、邻域连通性和计算预算；经典渐近收敛结论要求极慢的对数冷却，实际应用通常采用更快启发式降温。

## 相关方法与实践

- **自适应退火**：根据接受率调整温度或扰动尺度，减少人工调参。
- **禁忌搜索（Tabu Search）**：用短期记忆避免近期重复访问，适合具有良好局部移动的组合问题。
- 初始温度可通过期望接受率校准；每个温度水平安排多个候选移动，并多随机种子重复。
- 对约束问题设计可行邻域或明确的罚函数，避免搜索长时间停留在不可行区。

## 参考文献与 BibTeX

Kirkpatrick, S., Gelatt, C. D., & Vecchi, M. P. (1983). Optimization by Simulated Annealing. *Science*, 220(4598), 671–680. [DOI](https://doi.org/10.1126/science.220.4598.671)

```bibtex
@article{Kirkpatrick1983SimulatedAnnealing,
  author  = {Kirkpatrick, Scott and Gelatt, C. Daniel and Vecchi, Mario P.},
  title   = {Optimization by Simulated Annealing},
  journal = {Science},
  volume  = {220},
  number  = {4598},
  pages   = {671--680},
  year    = {1983},
  doi     = {10.1126/science.220.4598.671}
}
```
