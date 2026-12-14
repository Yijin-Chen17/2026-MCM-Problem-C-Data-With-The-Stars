# 元启发式算法（Metaheuristic Algorithms）

## 应用场景

用于搜索空间复杂、目标非凸/不连续、梯度不可得或含离散变量的问题。元启发式通过随机探索与候选解更新寻找高质量解，常用于路径规划、排程、参数标定和组合优化。

## 优势与局限

- **优势**：不要求目标可微或凸；可处理混合离散/连续变量；实现相对通用，能在有限时间内找到可行的高质量解。
- **局限**：通常不保证全局最优；性能依赖算法与超参数、初值和随机种子；不同算法的结果比较需要相同计算预算和重复实验。

## 粒子群优化（Particle Swarm Optimization, PSO）推导与 notation

设有 $N$ 个粒子，第 $i$ 个粒子在第 $t$ 轮的位置和速度分别为 $\mathbf{x}_i^{(t)}$、$\mathbf{v}_i^{(t)}$。记 $\mathbf{p}_i$ 为该粒子历史最优位置，$\mathbf{g}$ 为群体已发现的全局最优位置。更新规则为

$$\begin{aligned}
\mathbf{v}_i^{(t+1)}&=\omega\mathbf{v}_i^{(t)}+c_1\mathbf{r}_{1,i}^{(t)}\odot(\mathbf{p}_i-\mathbf{x}_i^{(t)})+c_2\mathbf{r}_{2,i}^{(t)}\odot(\mathbf{g}-\mathbf{x}_i^{(t)}),\\
\mathbf{x}_i^{(t+1)}&=\mathbf{x}_i^{(t)}+\mathbf{v}_i^{(t+1)}.
\end{aligned}$$

$\omega$ 是惯性权重，$c_1,c_2$ 分别控制个体经验与群体经验的吸引强度，$\mathbf{r}_{1,i},\mathbf{r}_{2,i}$ 为逐维独立 $U(0,1)$ 随机向量。每轮按目标函数更新个体最优和全局最优。最小化问题可直接按目标值比较，最大化问题则相应调整比较方向。

## 其他常用方法与实践

- **遗传算法（Genetic Algorithm, GA）**：通过选择、交叉、变异迭代更新种群；适合组合编码，需设计与问题结构匹配的编码和可行性修复规则。
- **模拟退火（Simulated Annealing, SA）**：以温度 $T$ 控制接受较差解的概率，常用 $P(\text{accept})=\exp(-\Delta E/T)$；降温安排影响探索和收敛。
- **约束处理**：采用可行性优先、罚函数、投影或修复算子；罚项要与目标尺度匹配，否则搜索可能被罚项主导。
- **报告规范**：比较基线算法；固定预算并用多个随机种子重复；汇报最佳值、中位数/离散程度、可行率、迭代次数和停止准则。
- 若需要可证明的最优性或最优界，应优先考虑精确方法（如混合整数规划、分支定界）；元启发式更适合求高质量近似解。

## 参考文献与 BibTeX

Kennedy, J., & Eberhart, R. (1995). Particle Swarm Optimization. In *Proceedings of ICNN'95—International Conference on Neural Networks*, 1942–1948. [DOI](https://doi.org/10.1109/ICNN.1995.488968)

```bibtex
@inproceedings{KennedyEberhart1995PSO,
  author    = {Kennedy, James and Eberhart, Russell},
  title     = {Particle Swarm Optimization},
  booktitle = {Proceedings of ICNN'95---International Conference on Neural Networks},
  pages     = {1942--1948},
  year      = {1995},
  doi       = {10.1109/ICNN.1995.488968}
}
```
