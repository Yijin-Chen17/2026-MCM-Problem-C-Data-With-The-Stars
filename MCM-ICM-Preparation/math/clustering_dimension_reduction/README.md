# 聚类与降维 / Clustering and Dimension Reduction

## 本板块解决什么问题

聚类在没有预设标签时寻找相似对象群组；降维将高维变量压缩为少量综合方向，便于可视化、去冗余和构造特征。聚类结果是依赖距离与预处理的模型产物，不应直接当作客观类别。

## 方法索引

| 方法 | 核心思想 | 链接 |
|---|---|---|
| K-means 聚类（K-means Clustering） | 最小化簇内平方距离 | [README](kmeans/README.md) |
| 凝聚层次聚类（Agglomerative Hierarchical Clustering） | 从单个样本开始逐步合并簇 | [README](agglomerative_clustering/README.md) |
| 分裂层次聚类（Divisive Hierarchical Clustering） | 从整体开始逐步拆分簇 | [README](divisive_clustering/README.md) |
| 主成分分析（Principal Component Analysis, PCA） | 保留最大方差的正交线性方向 | [README](pca/README.md) |
| t-SNE（t-distributed Stochastic Neighbor Embedding） | 保留局部邻域结构，用于超高维数据可视化 | [README](tsne/README.md) |

## 聚类方法对比

| 对比维度 | K-means | 凝聚层次聚类 | 分裂层次聚类 |
| --- | --- | --- | --- |
| **基本过程** | 交替分配样本和更新簇中心 | 自下而上，逐步合并簇 | 自上而下，逐步拆分簇 |
| **簇数** | 拟合前指定 $K$ | 建树时可不指定，之后选择切分层级 | 建树时可不指定，也可在目标簇数处停止 |
| **主要优势** | 数值数据上通常计算高效，簇中心易解释 | 树状图展示细到粗的关系，可灵活选用距离和连接方式 | 先观察宏观分组，再逐层细分；可选择不同拆分规则 |
| **主要局限** | 对初始化和异常值敏感，偏好紧凑簇 | 合并通常不可撤销；距离计算和存储在大数据下开销较高 | 分裂通常不可撤销；结果和计算开销依赖具体拆分算法 |
| **距离与形状** | 标准方法使用欧氏平方距离，适合大致紧凑的簇 | 可依连接方式表达不同结构；Ward 使用欧氏距离 | 取决于分裂规则；二分 K-means 偏好欧氏空间中的紧凑簇 |
| **适合的需求** | 已有候选簇数，需要快速分组和簇中心 | 希望探索不同粒度的层次关系 | 希望先做整体划分，再分析子群 |

三种方法都受预处理和异常值影响。应结合距离是否符合业务含义、簇的可解释性以及结果稳定性选择；完整层次树不等于自动确定了最合适的簇数。

## 进一步扩展

DBSCAN 可发现非球形簇并标记噪声；高斯混合模型（Gaussian Mixture Model）给出软聚类概率。UMAP 与 t-SNE 更适合探索性可视化，不应把低维图上的距离直接解释成原始空间距离。
