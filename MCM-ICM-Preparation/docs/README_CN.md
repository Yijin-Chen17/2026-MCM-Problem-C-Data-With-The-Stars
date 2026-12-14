# 美赛 (MCM/ICM) 备赛资料与算法脚手架仓库

[English Version (英文版本)](../README.md)

---

## 📌 项目介绍与定位

本仓库用于系统存放、沉淀和组织**美国大学生数学建模竞赛（MCM/ICM）**的实战算法脚手架、防御性预处理工具、基准模型库以及论文高阶排版资源。

针对美赛 96 小时实战高压环境，仓库全面围绕三人协同作战机制（代码手、建模手、论文手）进行工程化架构：

- **[`coding/`](../coding/)**：**代码手** 实战资料库（防御性数据清洗工具箱、基准模型库 Baseline、三件套规范脚本）。
- **[`math/`](../math/)**：数学方法按类别整理，入口见 [`math/README.md`](../math/README.md)。
- **[`writing/`](../writing/)**：**论文手** 实战资料库（官方最新 LaTeX / Word 论文模板、学术制图规范、特等奖 O 奖图表复现代码）。

---

## 📂 完整仓库结构

```text
.
├── README.md                                  # 英文版仓库主说明文件
├── docs/                                      # 文档与多语言说明
│   └── README_CN.md                           # 中文版仓库主说明文件
├── coding/                                    # 代码手算法与工具脚手架
│   ├── README.md                              # 代码库总览与调用指南
│   ├── baseline/                              # 基准模型库 (严格三件套标准: .py / README.md / GUIDE.md)
│   │   ├── requirements.txt                   # 基准模型依赖清单
│   │   ├── README.md                          # 基准库模型索引与选型说明 (01-09 全系列)
│   │   ├── 1-linear_regression/               # 01 - 线性与多项式回归 (OLS / RLM / WLS / Poly & LINE检验)
│   │   ├── 2-tree_models/                     # 02 - 树模型基准 (DT / RF / ET / GBR / HGB; 可选 XGB / LGBM)
│   │   ├── 3-time_series/                     # 03 - 时间序列基准 (ARIMA / SARIMAX / ETS / Naive)
│   │   ├── 4-generalized_and_regularized_linear/ # 04 - 广义线性分类与正则化回归 (Logistic / Ridge / Lasso / EN / Dummy)
│   │   ├── 5-clustering_and_dim_reduction/    # 05 - 无监督聚类与降维 (K-Means / Hierarchical / PCA)
│   │   ├── 6-evaluation_and_decision/         # 06 - 综合评价与多准则决策 (熵权/CRITIC-TOPSIS / AHP / GRA)
│   │   ├── 7-linear_and_integer_programming/  # 07 - 线性与混合整数精确规划 (LP / MILP, SciPy HiGHS)
│   │   ├── 8-graph_and_network/               # 08 - 图论与网络流 (最短路 / 中心性 / 最大流 / 最小费用流 / MST)
│   │   └── 9-metaheuristics_and_simulation/   # 09 - 元启发式优化与蒙特卡洛仿真 (GA / PSO / SA / Monte Carlo)
│   └── preprocessing/                         # 防御性数据预处理工具箱
│       ├── requirements.txt                   # 预处理核心轻量依赖清单
│       ├── README.md                          # 预处理工具箱工作流指引
│       ├── test_preprocessing_toolkit.py      # 预处理全套自动化单元测试
│       ├── 01_eda_and_audit/                  # 数据质量体检、高阶矩与 Table 1 导出
│       ├── 02_strings_and_categorical/        # 文本数值剥离、类别映射与独热/目标编码
│       ├── 03_missing_and_outliers/           # IQR 双端缩尾与 PCHIP 单调保形插值
│       ├── 04_transforms_and_scaling/         # 幂变换正态化与综合评价指标规范化
│       ├── 05_timeseries_and_momentum/        # 因果滑动窗口统计与 EWMA 动量特征工程
│       └── 06_spatial_and_smoothing/          # SG 滤波求导与 2D/3D 空间网格化剖分
└── writing/                                   # 论文手论文模板与可视化资料库
    ├── README.md                              # 论文写作规范与图表指南
    ├── 论文模版/                               # 论文排版模板
    │   ├── 2025美赛最新LaTeX模板(1)/           # 美赛官方 LaTeX 模板 (含宏包与样例)
    │   └── 全网最细致美赛论文模板.docx           # 细致批注版美赛 Word 模板
    └── 绘制代码模板/                           # 学术科研制图模板
        ├── 美赛绘图代码模板/                    # 学术配色方案与常用图表绘制脚本
        └── 美赛O奖绘图代码复现/                  # 历年特等奖（O 奖）论文经典图表复现
```

---

## 🤝 团队协同矩阵与角色准则

本仓库围绕美赛 96 小时实战时间线，采用严格的三角色分工与协同机制：

| 角色 / 板块 | 核心职责与边界 | 核心准则与工程哲学 | 核心交付物 |
| :--- | :--- | :--- | :--- |
| **代码手 (Coder)**<br>[`coding/`](../coding/) | 数据清洗、特征工程、基准模型与进阶算法实现 | **防御至上、透明抗造、拒绝黑盒**：<br>严禁 AutoML 黑盒，确保参数完全可控；具备极高工程容错性；严格遵循**“三件套（Tripartite Paradigm）”**标准规范。*(详见 [`coding/README.md`](../coding/README.md))* | 清洗后的特征矩阵、标准预测表、内生诊断分析产物与运行总账 |
| **建模手 (Modeler)**<br>[`math/`](../math/) | 数学模型选型、机理公式推导、模型假设与灵敏度设计 | **机理为先、数理严密**：<br>优先遵循真实物理/经济现实机理与客观约束；严密把控模型适用边界与参数敏感性分析。*(详见 [`math/README.md`](../math/README.md))* | 数学公式块、变量符号体系定义、灵敏度测试方案 |
| **论文手 (Writer)**<br>[`writing/`](../writing/) | 论文框架搭建、LaTeX/Word 排版、学术制图与逻辑叙事 | **出版水准、叙事闭环**：<br>采用 Overleaf LaTeX Booktabs 标准学术三线表与 300 DPI 统一配色图表；构建自洽连贯的模型叙事逻辑。*(详见 [`writing/README.md`](../writing/README.md))* | 美赛参赛完整论文、学术图表、摘要页 (Summary Sheet) |

---

## 🚀 快速导航

* 查阅代码库规范与工具概述：请访问 [`coding/README.md`](../coding/README.md)；
* 查阅全部 9 大基准模型（`01`–`09`）索引与调用指南：请访问 [`coding/baseline/README.md`](../coding/baseline/README.md)；
* 查阅数据预处理流程：请访问 [`coding/preprocessing/README.md`](../coding/preprocessing/README.md)；
* 按问题类别查阅数学建模方法：请访问 [`math/README.md`](../math/README.md)；
* 查阅论文排版模板或绘图规范：请访问 [`writing/README.md`](../writing/README.md)。
