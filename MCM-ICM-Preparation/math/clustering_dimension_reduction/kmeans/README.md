# K-means 聚类（K-means Clustering）

## 应用场景

用于将数值观测划分为 $K$ 个互斥群组，适合欧氏距离有意义、簇大致紧凑且尺度可比的数据，例如区域画像、客户分层和空间样点分组。

## 优势与局限

- **优势**：目标函数清楚、易实现、计算效率较高；簇中心可解释为组内均值。
- **局限**：须预先指定 $K$；对初始中心、异常值和量纲敏感；倾向球状、规模相近的簇；仅保证局部最优。

## 距离度量：欧氏距离与余弦相似度

标准 K-means 的“均值中心 + 簇内平方和”目标对应**欧氏平方距离**。直接把余弦距离 $1-\cos(\mathbf{x},\boldsymbol{\mu})$ 替换进标准 K-means，并继续用算术均值更新中心，一般不再是同一个可保证单调下降的 K-means 目标；因此这不属于标准 K-means。

如果样本方向比幅值更重要（如文本 TF-IDF 向量），可以使用**球面 K-means（Spherical K-means）**：先将每个非零样本单位化，然后分配到余弦相似度最高的簇，并将每簇向量和重新单位化为中心。目标是最大化簇内余弦相似度和：

$$\max_{\{C_k\},\,\|\boldsymbol{\mu}_k\|_2=1}\quad \sum_{k=1}^{K}\sum_{i\in C_k}\mathbf{x}_i^{\mathsf T}\boldsymbol{\mu}_k,\qquad \|\mathbf{x}_i\|_2=1,$$

固定簇分配时，最优中心为

$$\boldsymbol{\mu}_k=\frac{\sum_{i\in C_k}\mathbf{x}_i}{\left\|\sum_{i\in C_k}\mathbf{x}_i\right\|_2},$$

固定中心时，分配规则为 $c_i=\arg\max_k\mathbf{x}_i^{\mathsf T}\boldsymbol{\mu}_k$。这实现余弦相似度聚类，但应称为球面 K-means，而不是普通 K-means。零向量无法定义余弦相似度，应在建模前处理。

**实务选型**：幅值有含义时，保留原始尺度并用欧氏 K-means；只关心方向时，考虑球面 K-means。对样本和簇中心都归一化后，欧氏距离与余弦相似度排序一致，因为单位向量满足 $\|\mathbf{x}-\mathbf{y}\|_2^2=2(1-\cos(\mathbf{x},\mathbf{y}))$；但常见库中“只归一化样本后调用普通 K-means”更新的中心通常不再是单位向量，所以严格来说不等同于球面 K-means。

## 目标函数与交替优化

给定 $n$ 个观测 $\mathbf{x}_i\in\mathbb{R}^p$，将其划分为 $K$ 个簇 $C_1,\ldots,C_K$，簇中心为 $\boldsymbol{\mu}_k$。K-means 最小化簇内平方和（Within-Cluster Sum of Squares, WCSS）：

$$J=\sum_{k=1}^{K}\sum_{i\in C_k}\|\mathbf{x}_i-\boldsymbol{\mu}_k\|_2^2.$$

对给定簇分配 $C_k$，令 $\partial J/\partial\boldsymbol{\mu}_k=0$，可得最优中心为样本均值：

$$\boldsymbol{\mu}_k=\frac{1}{|C_k|}\sum_{i\in C_k}\mathbf{x}_i.$$

对给定中心，最小化平方距离意味着把每个样本分配给最近的中心：

$$c_i=\arg\min_{k\in\{1,\ldots,K\}}\|\mathbf{x}_i-\boldsymbol{\mu}_k\|_2^2.$$

算法交替执行“分配—更新”直至分配不变或目标改进低于阈值。记 $c_i$ 为样本 $i$ 的簇标签、$|C_k|$ 为簇 $k$ 的样本数。每一步不增加 $J$，但因目标非凸，结果取决于初始化；宜使用 K-means++ 初始化并以多个随机种子重复拟合。

## 簇数选择及相关方法

- **肘部法（Elbow Method）**：绘制 $K$ 对 WCSS，观察边际下降开始变缓的位置，用于选择超参数 $K$。肘点可能不明显，不是统计检验。
- **轮廓系数（Silhouette Score）**：比较样本簇内平均距离 $a(i)$ 与最近邻簇平均距离 $b(i)$，$s(i)=[b(i)-a(i)]/\max\{a(i),b(i)\}$；越接近 1 通常表示分离较好。
- 聚类前对量纲差异显著的特征做标准化；同时报告缩放方案、$K$ 的选择依据、随机初始化次数及簇画像。

## 参考文献与 BibTeX

Hartigan, J. A., & Wong, M. A. (1979). Algorithm AS 136: A K-Means Clustering Algorithm. *Applied Statistics*, 28(1), 100–108. [DOI](https://doi.org/10.2307/2346830)

```bibtex
@article{HartiganWong1979KMeans,
  author  = {Hartigan, J. A. and Wong, M. A.},
  title   = {Algorithm AS 136: A K-Means Clustering Algorithm},
  journal = {Applied Statistics},
  volume  = {28},
  number  = {1},
  pages   = {100--108},
  year    = {1979},
  doi     = {10.2307/2346830}
}
```
