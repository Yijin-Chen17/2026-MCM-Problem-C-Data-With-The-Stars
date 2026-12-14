# 假设检验与区间估计（Hypothesis Testing and Confidence Intervals）

## 应用场景

用于基于样本评估一个参数主张是否与数据矛盾，或给总体参数提供具有覆盖率解释的区间。检验与区间依赖抽样设计、模型假设及检验前设定；统计显著不等于实际影响大。

## 优势与局限

- **优势**：提供统一的抽样不确定性量化语言；区间同时呈现估计值和精度；假设检验可检验明确的科学主张。
- **局限**：$p$ 值不是原假设为真的概率，也不衡量效应大小；多重检验会增加假阳性；小样本近似可能不可靠。

## 推导与 notation

设 $\hat\theta$ 是总体参数 $\theta$ 的估计量，标准误为 $SE(\hat\theta)$。若在原假设 $H_0:\theta=\theta_0$ 下，统计量

$$T=\frac{\hat\theta-\theta_0}{SE(\hat\theta)}$$

服从或近似服从已知零分布 $F_0$，则双侧检验的 $p$ 值为

$$p=P_{H_0}\left(|T|\ge |t_{obs}|\right).$$

当 $p<\alpha$ 时，在显著性水平 $\alpha$ 下拒绝 $H_0$；这表示观测结果在 $H_0$ 下较不常见，而不是 $P(H_0\mid data)=p$。

若枢轴量 $T(\theta)=(\hat\theta-\theta)/SE(\hat\theta)$ 的分布已知，设其 $1-\alpha/2$ 分位数为 $q_{1-\alpha/2}$，双侧置信区间满足

$$P\left(\hat\theta-q_{1-\alpha/2}SE(\hat\theta)\le\theta\le\hat\theta+q_{1-\alpha/2}SE(\hat\theta)\right)=1-\alpha.$$

此处 $1-\alpha$ 是在重复抽样下区间覆盖固定真值的长期比例。正态均值且总体方差未知时，使用 Student-$t$ 分位数与样本标准差 $s/\sqrt{n}$；样本量较大时常用正态近似。

## 相关方法与报告

- **效应量与区间**：除 $p$ 值外报告估计效应、单位和置信区间。
- **多重比较**：Bonferroni 控制家族错误率；Benjamini–Hochberg 控制错误发现率。
- **Bootstrap**：通过重抽样近似估计量分布，适合解析标准误难推导的统计量，但须遵循数据依赖结构。
- 预先明确单侧/双侧、$\alpha$、主要终点和多重检验处理；时序/分组数据不能随意当作独立同分布样本。

## 参考文献与 BibTeX

Neyman, J., & Pearson, E. S. (1933). On the Problem of the Most Efficient Tests of Statistical Hypotheses. *Philosophical Transactions of the Royal Society A*, 231, 289–337. [DOI](https://doi.org/10.1098/rsta.1933.0009)

```bibtex
@article{NeymanPearson1933EfficientTests,
  author  = {Neyman, Jerzy and Pearson, Egon S.},
  title   = {On the Problem of the Most Efficient Tests of Statistical Hypotheses},
  journal = {Philosophical Transactions of the Royal Society A},
  volume  = {231},
  pages   = {289--337},
  year    = {1933},
  doi     = {10.1098/rsta.1933.0009}
}
```
