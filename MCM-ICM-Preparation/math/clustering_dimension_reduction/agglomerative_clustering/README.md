# 凝聚层次聚类（Agglomerative Hierarchical Clustering）

## 应用场景

当希望探索样本之间从细到粗的分组关系，或尚未确定簇数时，可以使用凝聚层次聚类。它从每个样本单独成簇开始，逐步合并相近的簇，得到可在不同层级切分的树状图。

## 优势与局限

- **优势**：建树时无需预先指定簇数；树状图展示合并次序和层次结构；可根据数据选择距离和簇间连接方式。
- **局限**：合并后通常不能撤销，早期选择会影响后续结果；对距离、连接方式、特征尺度和异常值敏感；大数据集的时间与内存开销可能较高。

## 方法与步骤

给定样本 $\mathbf{x}_1,\ldots,\mathbf{x}_n$，先选择样本间距离 $d(\mathbf{x}_i,\mathbf{x}_j)$ 和簇间距离 $D(A,B)$：

1. 将每个样本视为一个簇，共 $n$ 个簇。
2. 找到簇间距离最小的一对簇，将它们合并。
3. 根据连接方式更新新簇与其他簇的距离，重复合并，直到剩下一个簇或达到指定停止条件。
4. 若已构建完整树，在某个高度或指定簇数处切开树状图，得到所需分组。

树状图的叶节点是样本，分支记录合并顺序，合并高度的含义取决于连接方式。树状图不应自动视为真实类别，也不能仅凭叶节点的左右顺序判断样本距离。

### 常见连接方式

对两个非空簇 $A,B$，常见的距离定义如下：

| 连接方式 | 簇间距离或合并准则 | 特点 |
| --- | --- | --- |
| 单连接（Single） | $\min_{a\in A,b\in B}d(a,b)$ | 能连接不规则形状，但容易受噪声影响而形成长链 |
| 全连接（Complete） | $\max_{a\in A,b\in B}d(a,b)$ | 倾向紧凑的簇，但对较远的样本敏感 |
| 平均连接（Average） | $\frac{1}{\lvert A\rvert\lvert B\rvert}\sum_{a\in A}\sum_{b\in B}d(a,b)$ | 综合所有跨簇样本对的距离，介于单连接和全连接之间 |
| Ward | 选择使簇内平方和增量最小的一对簇 | 倾向紧凑的簇；标准形式用于欧氏距离 |

Ward 方法中，记簇均值为 $\boldsymbol{\mu}_A,\boldsymbol{\mu}_B$，合并导致的簇内平方和增量为

$$\Delta(A,B)=\frac{|A||B|}{|A|+|B|}\|\boldsymbol{\mu}_A-\boldsymbol{\mu}_B\|_2^2.$$

它与 K-means 都关注簇内平方和，但逐步合并的贪心结果不保证得到 K-means 在同一簇数下的最优划分。

## 简单例子与结果检查

一维样本为 $\{1,2,8,10\}$，采用欧氏距离和单连接：先合并 $\{1\},\{2\}$（距离 1），再合并 $\{8\},\{10\}$（距离 2），最后合并这两簇（距离 6）。在最后一次合并之前切树，可得到 $\{1,2\}$ 和 $\{8,10\}$。

- 聚类前根据变量含义决定是否标准化，并检查缺失值与异常值；不同距离和连接方式可能产生不同的树。
- 结合树状图、轮廓系数、业务解释和重采样稳定性选择切分层级；仅凭高度突变不一定能确定唯一簇数。
- 比较其他方法见[聚类方法对比](../README.md#聚类方法对比)。

## 参考文献与 BibTeX

Kaufman, L., & Rousseeuw, P. J. (1990). *Finding Groups in Data: An Introduction to Cluster Analysis*. Wiley.

```bibtex
@book{KaufmanRousseeuw1990FindingGroups,
  author    = {Kaufman, Leonard and Rousseeuw, Peter J.},
  title     = {Finding Groups in Data: An Introduction to Cluster Analysis},
  year      = {1990},
  publisher = {John Wiley \& Sons}
}
```
