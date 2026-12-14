# 05 - 无监督聚类与降维指南 (GUIDE)

> 本文档面向 MCM/ICM 队员，说明**欧氏 K-Means、凝聚层次聚类与 PCA 主成分分析**的数学原理、参数选取依据、以及如何利用 `cluster_profiles.csv` / `k_selection.csv` / `loadings.csv` 撰写美赛洞察分析。

---

## 一、 在美赛中的核心定位

1. **实体分群与梯队划分（`'kmeans'` / `'hierarchical'`）**：无标签数据时，把国家、城市、选手或消费群体划分为 $K$ 个互斥梯队（如“高发展低能耗型”、“高能耗追赶型”），常作为 C 题第 1 问或第 3 问的探索基准。
2. **共线指标降维与综合指数构造（`'pca'`）**：当几十个指标高度相关导致回归 VIF 暴增时，用 PCA 提取正交主成分得分 `PC1, PC2, ...`，既可用于下游回归建模，也能解释系统底层主矛盾。

---

## 二、 数理原理与实战注意事项

### 1. 欧氏 K-Means 目标函数
给定 $n$ 个观测 $\mathbf{x}_i \in \mathbb{R}^p$，K-Means 最小化簇内平方和（WCSS）：
$$J = \sum_{k=1}^{K} \sum_{i \in C_k} \|\mathbf{x}_i - \boldsymbol{\mu}_k\|_2^2, \qquad \boldsymbol{\mu}_k = \frac{1}{|C_k|}\sum_{i \in C_k} \mathbf{x}_i$$
* **为什么必须先 `standardize=True`**：量纲最大的特征（如 GDP 数值上万，比例指标在 0~1）会直接支配欧氏距离平方；标准化后各特征等价于在相关尺度上比较。
* **怎么定簇数 $K$**：结合 `analysis/k_selection.csv` 中的两类指标共同论证：
  * **肘部法则 (`inertia_wcss`)**：找下降斜率明显变缓的拐点；
  * **轮廓系数 (`silhouette_score`)**：越接近 1 表示簇内越紧致、簇间越分离；**Davies-Bouldin 指数**越低越好、**Calinski-Harabasz** 越高越好。

### 2. PCA 主成分方差最大化
对中心化（或标准化）数据矩阵 $X_c$ 的协方差（或相关）矩阵 $S$ 做特征分解 $S\mathbf{v}_j = \lambda_j \mathbf{v}_j$：
$$Z = X_c [\mathbf{v}_1, \dots, \mathbf{v}_r], \qquad \text{Explained Variance Ratio}_j = \frac{\lambda_j}{\sum_{\ell=1}^p \lambda_\ell}$$
* **怎么解释 `loadings.csv`**：某主成分列上载荷绝对值最大的几个原始特征，决定了该主成分的实际物理含义（如 `PC1` 在收入、教育上载荷均 $>0.5$，可命名为“社会经济综合发展因子”）。注意主成分整体正负号可翻转而不改变子空间。
* **`reconstruction_mse` 的隐藏用法**：如果某个样本在主成分空间重构误差显著偏高，说明它偏离了主流线性结构，是天然的多维异常点预警。

---

## 三、 论文写作模板 (English / LaTeX)

> **聚类分群与定 $K$ 依据**：
> "To uncover latent structural groupings across entities without supervisory labels, we standardize all features using training statistics and apply $K$-means clustering with $K$-means++ initialization. Evaluating candidate cluster counts $K \in [2, 8]$ via both the Within-Cluster Sum of Squares (WCSS) elbow criterion and the Silhouette coefficient, $K=3$ achieves the highest silhouette score while maintaining balanced cluster sizes. Based on the cluster-level feature profiles, the three cohorts are interpreted as ..."
>
> **PCA 降维表述**：
> "To eliminate severe multicollinearity among correlated indicators, we conduct Principal Component Analysis (PCA) on the standardized feature matrix. Retaining the top $r$ orthogonal components captures over $85\%$ of the cumulative variance, providing compact, uncorrelated latent indices for downstream modeling."
