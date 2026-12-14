# 距离（Distance）

## 应用场景

比较对象时，首先要明确“相近”指什么：欧氏距离比较向量在空间中的位置，余弦相似度比较向量方向，KL 散度比较两个概率分布。它们回答的问题不同，选择应由数据含义和建模目标决定。

## 欧氏距离（Euclidean Distance）

对两个 $p$ 维向量 $\mathbf{x}=(x_1,\ldots,x_p)$ 和 $\mathbf{y}=(y_1,\ldots,y_p)$，欧氏距离是两点之间的直线距离：

$$d(\mathbf{x},\mathbf{y})=\|\mathbf{x}-\mathbf{y}\|_2=\sqrt{\sum_{j=1}^{p}(x_j-y_j)^2}.$$

距离越小，两点在所用坐标尺度下越接近。例如 $\mathbf{x}=(1,2)$、$\mathbf{y}=(4,6)$ 时，距离为 $\sqrt{3^2+4^2}=5$。欧氏距离非负、对称，满足三角不等式，且距离为零当且仅当两向量相同。

- **适用**：特征数值和幅度有意义的场景，如空间距离、邻近搜索和标准 [K-means](../../clustering_dimension_reduction/kmeans/README.md)。
- **注意**：结果受量纲影响；例如收入可能压过年龄。应根据问题选择是否标准化或加权，不能机械地消除有实际意义的尺度差异。异常值和高维数据也可能影响距离的区分能力。
- **平方欧氏距离**：K-means 使用 $\|\mathbf{x}-\mathbf{y}\|_2^2$；它与欧氏距离给出相同的最近邻排序，但平方后一般不满足三角不等式。

## 马氏距离（Mahalanobis Distance）

对 $p$ 维向量 $\mathbf{x},\mathbf{y}$ 和正定协方差矩阵 $\Sigma$，马氏距离考虑特征尺度和相关性：

$$d_M(\mathbf{x},\mathbf{y})=\sqrt{(\mathbf{x}-\mathbf{y})^{\mathsf T}\Sigma^{-1}(\mathbf{x}-\mathbf{y})}.$$

常以总体或样本均值作为 $\mathbf{y}$，衡量观测点相对于数据中心的偏离。若 $\Sigma=I$，它就是欧氏距离。例如 $\Sigma=\operatorname{diag}(4,1)$ 时，$(2,0)$ 到原点的马氏距离为 $1$。

- **适用**：异常值检测、考虑相关性的聚类与分类，以及多元统计分析。
- **注意**：协方差应来自有意义的参考总体或训练集；估计受异常值、样本量和共线性影响。矩阵奇异或病态时可考虑降维、正则化或稳健估计，并说明选择。只有在相应分布及参数处理假设成立时才能使用卡方阈值；参见[多元正态性检验](../distribution_tests/README.md)。

## Fréchet 距离（Fréchet Distance）

Fréchet 距离比较两条**有方向的曲线**，考虑曲线上点的先后顺序。设连续曲线 $P,Q:[0,1]\to\mathbb{R}^p$，$\alpha,\beta:[0,1]\to[0,1]$ 为连续非递减满射，则连续 Fréchet 距离为

$$d_F(P,Q)=\inf_{\alpha,\beta}\max_{t\in[0,1]}\|P(\alpha(t))-Q(\beta(t))\|_2.$$

想象人和狗分别沿两条曲线从起点走到终点，可以改变速度或停下，但不能后退；距离是完成行程所需的最短牵引绳长度。例如 $P(t)=(t,0)$、$Q(t)=(t,1)$ 的距离为 $1$。它对遍历顺序敏感，与只比较点集的 Hausdorff 距离不同。

- **适用**：比较移动轨迹、道路形状和按顺序采样的曲线。
- **注意**：离散 Fréchet 距离只匹配给定采样点，通常与连续版本不同；结果受采样密度、方向、坐标尺度和点间距离影响。比较经纬度时应选用合适的地理距离或投影。
- **名称区分**：生成模型评价中的 Fréchet Inception Distance（FID）比较特征分布的高斯近似，并非这里的曲线距离。
## 余弦相似度（Cosine Similarity）

对于非零向量，余弦相似度衡量夹角的余弦：

$$\operatorname{cos}(\mathbf{x},\mathbf{y})=\frac{\mathbf{x}^{\mathsf T}\mathbf{y}}{\|\mathbf{x}\|_2\|\mathbf{y}\|_2}.$$

其值在 $[-1,1]$：越接近 $1$ 表示方向越一致，$0$ 表示正交，$-1$ 表示方向相反。例如 $(1,2)$ 与 $(2,4)$ 的余弦相似度为 $1$，虽然它们的长度不同。若向量分量均非负，取值范围为 $[0,1]$。

- **适用**：方向或相对组成比长度更重要的场景，如文本向量和用户偏好向量的相似性比较。
- **注意**：零向量的余弦相似度无定义；它忽略正比例缩放，不能区分方向相同但规模不同的向量。特征缩放仍可能改变方向，因而也会改变相似度。
- **与距离的关系**：常用 $1-\operatorname{cos}(\mathbf{x},\mathbf{y})$ 表示余弦距离，但它一般不满足三角不等式。对单位向量 $\mathbf{u},\mathbf{v}$，有 $\|\mathbf{u}-\mathbf{v}\|_2^2=2(1-\mathbf{u}^{\mathsf T}\mathbf{v})$，因此两种度量给出一致的相似性排序。

## KL 散度（Kullback–Leibler Divergence）（非对称距离）

![alt text](image.png)

KL 散度衡量用分布 $Q$ 近似分布 $P$ 时的信息差异。对相同离散取值集合上的概率分布 $P$ 和 $Q$，定义为

$$D_{\mathrm{KL}}(P\|Q)=\sum_i P(i)\log\frac{P(i)}{Q(i)}.$$

其中 $P(i),Q(i)\geq0$，各自的概率之和为 $1$。约定 $P(i)=0$ 的项贡献为零；若某项 $P(i)>0$ 但 $Q(i)=0$，则散度为 $+\infty$。自然对数的单位为 nat，以 $2$ 为底时单位为 bit。

KL 散度总是非负，且当 $P=Q$ 时为零；它通常不对称，也不满足三角不等式，因此不是数学意义上的距离。方向有意义：$D_{\mathrm{KL}}(P\|Q)$ 中，期望按 $P$ 加权，一般不等于 $D_{\mathrm{KL}}(Q\|P)$。

例如 $P=(0.5,0.5)$、$Q=(0.75,0.25)$ 时，使用自然对数可得 $D_{\mathrm{KL}}(P\|Q)\approx0.144$ nat，而 $D_{\mathrm{KL}}(Q\|P)\approx0.131$ nat。

- **适用**：比较概率模型与参考分布、构造概率模型的优化目标，以及信息论分析。连续分布可用积分形式，但须确保分布定义及其支持集满足要求。
- **注意**：输入必须是同一取值空间上的概率分布，不能直接把任意特征向量当作概率。根据有限样本估计分布时，零概率、分箱与平滑会影响结果；使用平滑时应报告方法。
- **与熵的关系**：交叉熵 $H(P,Q)=H(P)+D_{\mathrm{KL}}(P\|Q)$。当 $P$ 固定时，最小化交叉熵等价于最小化该方向的 KL 散度；参见[熵与信息量](../entropy/README.md)。

## 如何选择

| 对比 | 欧氏距离 | 余弦相似度 | KL 散度 |
| --- | --- | --- | --- |
| 输入 | 同维数的数值向量 | 同维数的非零向量 | 同一取值空间上的概率分布 |
| 比较重点 | 位置和幅度差异 | 方向相似性 | 用 $Q$ 近似 $P$ 的分布差异 |
| 对称性 | 对称 | 对称 | 一般不对称 |
| 数值解释 | 越小越接近 | 越大方向越接近 | 越小分布越接近；可能为无穷大 |

如果需要对称的分布比较，可以考虑 Jensen–Shannon 散度：令 $M=(P+Q)/2$，则 $\operatorname{JS}(P,Q)=\frac12D_{\mathrm{KL}}(P\|M)+\frac12D_{\mathrm{KL}}(Q\|M)$。JS 散度本身不是距离，但其平方根满足距离的性质。

## 参考文献与 BibTeX

Alt, H., & Godau, M. (1995). Computing the Fréchet Distance between Two Polygonal Curves. *International Journal of Computational Geometry & Applications*, 5(1–2), 75–91. [DOI](https://doi.org/10.1142/S0218195995000064)

Mahalanobis, P. C. (1936). On the Generalised Distance in Statistics. *Proceedings of the National Institute of Sciences of India*, 2(1), 49–55.

Manning, C. D., Raghavan, P., & Schütze, H. (2008). *Introduction to Information Retrieval*. Cambridge University Press. [书籍网站](https://nlp.stanford.edu/IR-book/)

Kullback, S., & Leibler, R. A. (1951). On Information and Sufficiency. *The Annals of Mathematical Statistics*, 22(1), 79–86. [DOI](https://doi.org/10.1214/aoms/1177729694)

```bibtex
@book{Manning2008IntroductionIR,
  author    = {Manning, Christopher D. and Raghavan, Prabhakar and Sch{\"u}tze, Hinrich},
  title     = {Introduction to Information Retrieval},
  year      = {2008},
  publisher = {Cambridge University Press}
}

@article{KullbackLeibler1951Information,
  author  = {Kullback, Solomon and Leibler, Richard A.},
  title   = {On Information and Sufficiency},
  journal = {The Annals of Mathematical Statistics},
  volume  = {22},
  number  = {1},
  pages   = {79--86},
  year    = {1951},
  doi     = {10.1214/aoms/1177729694}
}
```
