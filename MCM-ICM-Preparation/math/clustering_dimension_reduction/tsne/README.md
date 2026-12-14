# t-SNE（t-distributed Stochastic Neighbor Embedding）

## 应用场景

t-SNE 将高维数据映射到二维或三维空间，主要用于探索性可视化，观察局部邻域、可能的群组和异常结构。它可作为 PCA 等线性降维的补充，但通常不是为可解释的特征压缩或新样本预测设计的。

## 优势与局限

- **优势**：擅长呈现局部邻域关系；能揭示高维数据中的局部群组结构；对复杂非线性流形的可视化通常优于线性投影。
- **局限**：优化目标非凸、对随机初始化和超参数敏感；簇间距离、簇大小及簇密度通常不能按图形直观比较；每次拟合得到的坐标轴和整体布局不具唯一性；经典 t-SNE 不能自然地将新样本映射到已拟合图中。

## 概率建模与目标函数（含 notation）

给定高维观测 $\mathbf{x}_1,\ldots,\mathbf{x}_n$，t-SNE 在高维空间中以条件概率衡量点 $\mathbf{x}_j$ 是 $\mathbf{x}_i$ 邻居的相似程度：

$$p_{j\mid i}=\frac{\exp\left(-\|\mathbf{x}_i-\mathbf{x}_j\|_2^2/(2\sigma_i^2)\right)}{\sum_{k\ne i}\exp\left(-\|\mathbf{x}_i-\mathbf{x}_k\|_2^2/(2\sigma_i^2)\right)},\qquad p_{i\mid i}=0.$$

每个点的带宽 $\sigma_i$ 通常通过预设的困惑度（perplexity）确定。将条件概率对称化并归一化：

$$p_{ij}=\frac{p_{j\mid i}+p_{i\mid j}}{2n},\qquad p_{ii}=0.$$

在低维空间中，令 $\mathbf{y}_i\in\mathbb{R}^d$（常取 $d=2$ 或 $3$），用自由度为 1 的 Student-$t$ 分布定义相似度：

$$q_{ij}=\frac{(1+\|\mathbf{y}_i-\mathbf{y}_j\|_2^2)^{-1}}{\sum_{k\ne l}(1+\|\mathbf{y}_k-\mathbf{y}_l\|_2^2)^{-1}},\qquad q_{ii}=0.$$

最终通过最小化高维相似分布 $P$ 与低维分布 $Q$ 的 KL 散度来确定嵌入坐标：

$$\mathcal{L}=KL(P\|Q)=\sum_{i\ne j}p_{ij}\log\frac{p_{ij}}{q_{ij}}.$$

其中 $n$ 为样本数，$\sigma_i$ 控制点 $i$ 的高斯邻域尺度，$p_{ij}$ 和 $q_{ij}$ 分别表示高、低维空间中点对的相似概率。非对称 KL 散度更强烈地惩罚高维近邻在低维中被分开，因此 t-SNE 侧重保持局部邻域；它不保证全局距离或簇间间隔具有原空间含义。

## 相关方法与使用建议

- **困惑度（Perplexity）**：近似控制每个点关注的邻居规模；需结合样本量尝试多个值并检查结构是否稳定。
- **PCA 预处理**：高维稠密数据常先用 PCA 降至适中维数，以降低噪声和计算成本；预处理维数和标准化应报告。
- **UMAP**：另一类邻域图嵌入方法，通常对大样本更高效；具体结果仍依赖参数与数据。
- 用多种随机种子和参数重复绘图；若需要聚类标签，优先在原始特征或有明确定义的表示空间中聚类，而不是把 t-SNE 图上形成的视觉簇直接当作分类结果。

## 参考文献与 BibTeX

van der Maaten, L., & Hinton, G. (2008). Visualizing Data using t-SNE. *Journal of Machine Learning Research*, 9, 2579–2605. [JMLR 论文页与 PDF](https://www.jmlr.org/papers/v9/vandermaaten08a.html)

```bibtex
@article{VanDerMaatenHinton2008TSNE,
  author  = {van der Maaten, Laurens and Hinton, Geoffrey},
  title   = {Visualizing Data using t-SNE},
  journal = {Journal of Machine Learning Research},
  volume  = {9},
  pages   = {2579--2605},
  year    = {2008},
  url     = {https://www.jmlr.org/papers/v9/vandermaaten08a.html}
}
```
