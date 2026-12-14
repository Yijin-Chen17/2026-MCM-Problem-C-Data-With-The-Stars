# 遗传算法（Genetic Algorithm, GA）

## 应用场景

适用于离散组合、复杂约束或目标不可微的问题，尤其当候选解可以自然编码为排列、二进制串或参数向量时。典型任务包括路径安排、排程、选址和特征子集选择。

## 优势与局限

- **优势**：可在较广的搜索空间维持多个候选解；交叉操作能组合不同解的结构；不依赖梯度。
- **局限**：不保证全局最优；编码和遗传算子需针对问题设计；种群多样性不足时可能早熟收敛；约束修复可能造成偏差。

## 演化步骤与 notation

设第 $t$ 代种群为 $P_t=\{\mathbf{z}_1^{(t)},\ldots,\mathbf{z}_N^{(t)}\}$，个体 $\mathbf{z}$ 表示一个候选解，适应度 $F(\mathbf{z})$ 衡量其质量。一次迭代依次执行：

1. **选择**：依据适应度从 $P_t$ 抽取父代，例如轮盘赌选择 $P(\mathbf{z}_i)=F_i/\sum_j F_j$（最大化且 $F_i\ge0$ 时）。
2. **交叉**：以概率 $p_c$ 对父代进行重组，生成子代，继承并组合候选解片段。
3. **变异**：以概率 $p_m$ 对子代基因位/参数做随机扰动，维持搜索多样性。
4. **替换**：形成新一代 $P_{t+1}$；精英策略可将当前最优个体直接保留。

对最小化目标 $J(\mathbf{z})$，适应度可用排序或单调变换构造，避免将任意平移后的目标值直接用于轮盘赌而改变选择压力。算法终止于达到迭代上限、目标阈值或连续若干代无改进。$N,p_c,p_m$ 分别为种群规模、交叉率和变异率；它们是算法超参数，应通过相同预算的验证实验选择。

## 相关方法与实践

- **差分进化（Differential Evolution）**：连续变量上利用种群向量差构造变异方向，参数向量优化中常用。
- **约束处理**：优先设计保持可行性的编码/算子；也可用修复算法或罚函数，并报告惩罚系数。
- 对排列问题设计排列交叉与交换/逆序变异，避免普通逐位操作破坏解结构。
- 多随机种子重复运行，报告目标分布、可行率和运行预算，不只展示单次最佳结果。

## 参考文献与 BibTeX

Holland, J. H. (1975). *Adaptation in Natural and Artificial Systems*. University of Michigan Press. [出版信息](https://mitpress.mit.edu/9780262581110/adaptation-in-natural-and-artificial-systems/)

```bibtex
@book{Holland1975Adaptation,
  author    = {Holland, John H.},
  title     = {Adaptation in Natural and Artificial Systems},
  year      = {1975},
  publisher = {University of Michigan Press},
  address   = {Ann Arbor}
}
```
