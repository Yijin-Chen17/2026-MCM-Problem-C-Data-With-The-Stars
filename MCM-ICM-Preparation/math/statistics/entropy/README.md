# 熵与信息量（Entropy and Information Theory）

## 应用场景

熵用于量化离散随机变量分布的不确定性，常用于决策树的信息增益、类别分布比较、综合评价中的熵权法，以及信息论问题。它不是对“重要性”的普适度量；熵权反映样本在某指标上的差异程度，不代表该指标的因果或专家重要性。

## 优势与局限

- **优势**：定义简洁、可比较概率分布的不确定性；信息增益可用于特征划分；对熵权评价提供数据驱动的权重基准。
- **局限**：结果依赖概率估计、分箱和归一化；样本稀疏时估计偏差明显；熵权容易把离散度误读为价值重要性。

## 定义与熵权推导

离散随机变量 $X$ 取值为 $x_1,\ldots,x_K$，概率为 $p_k=P(X=x_k)$，满足 $p_k\geq0$ 且 $\sum_k p_k=1$。Shannon 熵定义为

$$H(X)=-\sum_{k=1}^{K}p_k\log p_k,$$

并约定 $0\log 0=0$。使用以 $2$ 为底的对数时单位为 bit；以自然对数时单位为 nat。给定类别标签 $Y$ 与特征 $X$，信息增益为

$$IG(Y;X)=H(Y)-H(Y\mid X),$$

其中 $H(Y\mid X)=\sum_xP(X=x)H(Y\mid X=x)$。

在熵权法中，令 $z_{ij}\geq0$ 为第 $i$ 个对象在指标 $j$ 上经过同向化、归一化后的值，定义 $p_{ij}=z_{ij}/\sum_{i=1}^{n}z_{ij}$。对 $m$ 个对象、$q$ 个指标，指标熵与差异系数为

$$e_j=-\frac{1}{\ln m}\sum_{i=1}^{m}p_{ij}\ln p_{ij},\qquad d_j=1-e_j.$$

若 $\sum_j d_j>0$，熵权为

$$w_j=\frac{d_j}{\sum_{r=1}^{q}d_r},\qquad \sum_jw_j=1.$$

$e_j$ 越大表示该指标样本分布越均匀，差异系数越小，最终权重越低。常数指标会导致 $p_{ij}$ 定义退化，应预先剔除或按约定设 $d_j=0$；需明确效益型/成本型指标的正向化方式。

## 相关方法

- **交叉熵（Cross-Entropy）**：$H(P,Q)=-\sum_xP(x)\log Q(x)$，常用于概率预测损失。
- **KL 散度（Kullback–Leibler Divergence）**：$D_{KL}(P\|Q)=\sum_xP(x)\log[P(x)/Q(x)]$，不对称，不能视为普通距离。
- **熵权-TOPSIS**：熵权给出客观权重，再以到正/负理想解距离排序；权重敏感性仍需检查。
- 概率为零时做平滑或合并稀有类别，并说明估计策略；不同对数底数只改变熵尺度，不改变归一化熵权。

## 参考文献与 BibTeX

Shannon, C. E. (1948). A Mathematical Theory of Communication. *Bell System Technical Journal*, 27(4), 623–656. [DOI](https://doi.org/10.1002/j.1538-7305.1948.tb00917.x)

```bibtex
@article{Shannon1948MathematicalTheory,
  author  = {Shannon, Claude E.},
  title   = {A Mathematical Theory of Communication},
  journal = {Bell System Technical Journal},
  volume  = {27},
  number  = {4},
  pages   = {623--656},
  year    = {1948},
  doi     = {10.1002/j.1538-7305.1948.tb00917.x}
}
```
