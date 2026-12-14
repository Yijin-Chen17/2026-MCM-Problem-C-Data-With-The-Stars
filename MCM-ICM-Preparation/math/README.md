# Math / 数学建模方法库

面向 MCM/ICM 建模手的**基础数学方法导航**。按问题类型选方法；每个方法页依次说明应用场景、优缺点、可用于论文的模型推导与 notation、扩展方法，以及经典论文链接和 BibTeX。公式可直接复制到 LaTeX；实际使用时应结合题意说明假设、量纲与参数来源。

## 按问题类型导航

| 板块 | 解决的问题 | 方法索引 |
|---|---|---|
| [统计建模与推断](statistics/README.md) | 量化样本证据、估计不确定性与信息量 | [距离、相似度与散度](statistics/distance/README.md) · [熵与信息量 Entropy](statistics/entropy/README.md) · [假设检验与区间估计](statistics/inference/README.md) |
| [机器学习方法](machine_learning/README.md) | 回归、分类与集成树模型 | [线性回归](machine_learning/linear_regression/README.md) · [Logistic 回归](machine_learning/logistic_regression/README.md) · [决策树 Decision Tree](machine_learning/decision_tree/README.md) · [随机森林 Random Forest](machine_learning/random_forest/README.md) · [XGBoost](machine_learning/xgboost/README.md) |
| [元启发式算法](metaheuristics/README.md) | 求解复杂、非凸或无解析梯度的优化问题 | [粒子群优化 PSO](metaheuristics/particle_swarm/README.md) · [遗传算法 GA](metaheuristics/genetic_algorithm/README.md) · [模拟退火 SA](metaheuristics/simulated_annealing/README.md) |
| [随机模拟与不确定性](simulation/README.md) | 传播随机输入不确定性、估计概率与区间 | [蒙特卡洛模拟 Monte Carlo](simulation/monte_carlo/README.md) |
| [时间序列与预测](time_series/README.md) | 建模时间依赖并预测未来 | [ARIMA](time_series/arima/README.md) · [LSTM](time_series/lstm/README.md) |
| [聚类与降维](clustering_dimension_reduction/README.md) | 发现群组、压缩变量、解释结构 | [K-means 聚类](clustering_dimension_reduction/kmeans/README.md) · [凝聚层次聚类](clustering_dimension_reduction/agglomerative_clustering/README.md) · [分裂层次聚类](clustering_dimension_reduction/divisive_clustering/README.md) · [主成分分析 PCA](clustering_dimension_reduction/pca/README.md) · [t-SNE](clustering_dimension_reduction/tsne/README.md) |
| [综合评价与决策](decision/README.md) | 多指标排序、权重估计与方案选择 | [层次分析法 AHP 与 TOPSIS](decision/ahp_topsis/README.md) · [夏普利值 Shapley Value](decision/shapley_value/README.md) |
| [图论与网络](graph/README.md) | 路径、连通性、网络流与关系结构 | [最短路径 Shortest Path](graph/shortest_path/README.md) |

## 文件夹结构

```text
math/
├── statistics/                 # 统计建模与推断
│   ├── distance/                # 距离、相似度与散度
│   ├── entropy/                 # 熵与信息量
│   └── inference/               # 假设检验与区间估计
├── machine_learning/            # 机器学习方法
│   ├── linear_regression/       # 线性回归与正则化
│   ├── logistic_regression/
│   ├── decision_tree/
│   ├── random_forest/
│   └── xgboost/
├── metaheuristics/              # 元启发式算法
│   ├── particle_swarm/
│   ├── genetic_algorithm/
│   └── simulated_annealing/
├── simulation/monte_carlo/       # 随机模拟与不确定性
├── time_series/                  # 时间序列与预测
│   ├── arima/
│   └── lstm/
├── clustering_dimension_reduction/
│   ├── agglomerative_clustering/
│   ├── divisive_clustering/
│   ├── kmeans/
│   ├── pca/
│   └── tsne/
├── decision/                     # 综合评价与决策
│   ├── ahp_topsis/
│   └── shapley_value/
└── graph/shortest_path/          # 图论与网络
```

## 选型提示

- **目标是解释或预测连续响应**：以最小二乘回归建立透明基准；残差结构不符合假设时，应改模型或使用稳健/广义模型。
- **特征多或共线性强**：在线性回归中考虑 Ridge、Lasso 或 Elastic Net，并用交叉验证选择正则化强度。
- **表格数据存在非线性**：可将随机森林作为稳健基线，XGBoost 用于提升预测性能；比较时采用样本外验证。
- **序列存在长期依赖且数据量足够**：可考虑 LSTM；小样本时优先比较 ARIMA、ETS 等更简洁基线。
- **目标是无标签分组/综合指标**：分别考虑 K-means 和 PCA；聚类数、标准化及主成分解释率都需要报告。
- **目标是多指标方案排序**：AHP 可表达专家判断，TOPSIS 可按与理想解距离排序；权重和标准化方式要做敏感性分析。
- **目标涉及地理/交通/依赖关系**：抽象为带权图后选择最短路径算法；负边权时不能直接用 Dijkstra。
- **目标是量化输入不确定性或情景风险**：用蒙特卡洛模拟传播输入分布，并报告区间与收敛误差。
- **目标是按历史序列外推**：先检查趋势、季节性和残差，再选择 ARIMA 等时序模型并进行滚动样本外验证。

## 写作约定

各方法 README 中的论文表述是可复用的数学骨架，不应代替题目背景。符号以单篇文档为局部定义；BibTeX 键可按论文统一命名规范调整。文献链接优先指向 DOI、出版方页面或稳定的原始资料。
