# 蒙特卡洛模拟（Monte Carlo Simulation）

## 应用场景

当解析解难以获得，或需要传播多个不确定输入对输出的影响时，通过从指定概率分布抽样、重复运行模型来估计期望、概率和区间。例如需求风险、系统可靠性、供应链情景和模型参数不确定性。

## 优势与局限

- **优势**：适用范围广，能处理非线性模型与复杂输出分布；实施简单；可直观生成风险分布。
- **局限**：收敛速度通常为 $O(N^{-1/2})$；尾部概率需要大量样本；输入分布、相关性设错会导致精确但错误的结论。

## 估计量推导与 notation

令输入随机向量 $\mathbf{X}\sim P$，模型输出为 $Y=g(\mathbf{X})$，目标为 $\mu=\mathbb{E}[g(\mathbf{X})]$。生成 $N$ 个独立样本 $\mathbf{X}^{(1)},\ldots,\mathbf{X}^{(N)}$ 后，蒙特卡洛估计量为

$$\hat\mu_N=\frac{1}{N}\sum_{i=1}^{N}g(\mathbf{X}^{(i)}).$$

若输出方差有限，则由大数定律 $\hat\mu_N\to\mu$，中心极限定理给出近似标准误

$$\widehat{SE}(\hat\mu_N)=\frac{s_g}{\sqrt{N}},\qquad s_g^2=\frac{1}{N-1}\sum_{i=1}^{N}\left(g(\mathbf{X}^{(i)})-\hat\mu_N\right)^2.$$

对事件 $g(\mathbf{X})\in A$，其发生概率 $p=P(g(\mathbf{X})\in A)$ 可用样本比例估计：

$$\hat p_N=\frac{1}{N}\sum_{i=1}^{N}\mathbb{I}\{g(\mathbf{X}^{(i)})\in A\},\qquad \widehat{SE}(\hat p_N)=\sqrt{\frac{\hat p_N(1-\hat p_N)}{N}}.$$

其中 $\mathbb{I}\{\cdot\}$ 为指示函数。输入相关时需联合抽样保留依赖；蒙特卡洛误差只反映有限次抽样误差，不包含模型结构和输入分布的不确定性。

## 相关方法与实践

- **方差缩减**：共同随机数、控制变量、重要抽样等可在相同计算预算下提升精度。
- **重要抽样（Importance Sampling）**：从更常产生目标事件的分布 $Q$ 抽样，并用权重 $p(x)/q(x)$ 校正期望，适合稀有事件。
- **收敛检查**：增加 $N$ 并记录估计值/区间变化；随机种子保证可复现，但不应只报告一次抽样结果。
- 进行全局敏感性分析时，应说明输入范围/分布、依赖关系、抽样设计和模拟次数，并区分模型不确定性与数值误差。

## 参考文献与 BibTeX

Metropolis, N., & Ulam, S. (1949). The Monte Carlo Method. *Journal of the American Statistical Association*, 44(247), 335–341. [DOI](https://doi.org/10.1080/01621459.1949.10483310)

```bibtex
@article{MetropolisUlam1949MonteCarlo,
  author  = {Metropolis, Nicholas and Ulam, Stanislaw},
  title   = {The Monte Carlo Method},
  journal = {Journal of the American Statistical Association},
  volume  = {44},
  number  = {247},
  pages   = {335--341},
  year    = {1949},
  doi     = {10.1080/01621459.1949.10483310}
}
```
