# 基准模型库 (Baseline Models)

本目录包含用于数学建模竞赛的经典基准模型脚手架（纯数据处理与建模产出层，已剥离绘图、LaTeX 生成与下游通用评估；各模型为独立单文件实现，数据预处理统一前置到 [`coding/preprocessing/`](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/README.md)）。

---

## 整体输入 / 输出规范

* **输入**：提前划分并完成基础预处理的 `train`、`val`（可选）、`test`（可选），均支持在各自模型中直接传入 **CSV 文件路径** 或 **`pd.DataFrame`**。
* **内置审查机制**：模型拟合前会自动校验缺失列、空表、非数值特征、`NaN`/`±Inf`、常量列、时序因果交叠等，并对偏态、离群、量纲悬殊、时间断裂等问题给出调用 `coding/preprocessing/` 的建议。
* **特别保留的模型内生目标变换**（与纯前置预处理区分）：
  * `1-linear_regression` 的 `target_transform`（`'log'` / `'boxcox'` / `'sqrt'`）与 `3-time_series` 的 `enforce_positive`（对数非负保护）**涉及预测后自动逆变换还原原始物理量纲**，因此保留在各自模型内部，仅在训练集拟合变换参数（防泄露），并在输出 `predictions.csv` 时自动还原物理尺度。
* **输出目录结构（每次选择单个 `model_type`，自动分文件夹落盘）**：

```text
<output_dir>/<run_name>/          # run_name 默认等于 model_type，如 rf / gbr / ols / arima
├── predictions.csv               # train / val / test 的标准化预测结果表 (含 split 与 sample_index)
├── future_forecast.csv           # [仅时序且 forecast_steps > 0] 未来外推预测与置信区间
├── run_manifest.json             # [机器总账] 数据分布摘要、审查报告、内生标量、用途索引
├── run_report.md                 # [人类速览] 自动生成的中文运行摘要报告
└── analysis/                     # 离开模型本体无法事后反推的内生分析表
    ├── coefficients.csv          # [01 回归] 系数、标准误、t/p 值、significance 星号与标准化 Beta
    ├── vif.csv                   # [01 回归] 多重共线性 VIF 表
    ├── feature_importance.csv    # [02 树模型] MDI 与 Permutation 双轨特征重要性及各自排名
    ├── cv_scores.csv             # [02 树模型] 训练集 K 折稳定度明细
    ├── stationarity.csv          # [03 时序] ADF / KPSS 平稳性检验表
    ├── order_selection.csv       # [03 时序] AIC / BIC 网格定阶搜索表
    └── model_params.csv          # [03 时序] 模型参数及显著性表
```

---

## 模型索引

* [**01 - 线性回归基准模型 (1-linear_regression)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/1-linear_regression/README.md)
  * **可选模型 (`model_type`)**：`'ols'`（普通最小二乘）、`'rlm'`（Huber 稳健回归）。
  * **产出内容**：`predictions.csv`（含置信/预测区间）、`coefficients.csv`、`vif.csv`、`run_manifest.json` + `run_report.md`（含 DW / Breusch-Pagan / Jarque-Bera 等 LINE 检验结果）。

* [**02 - 树模型基准模型 (2-tree_models)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/2-tree_models/README.md)
  * **可选模型 (`model_type`)**：内置零额外依赖 `'rf'`（随机森林）、`'dt'`（单决策树）、`'et'`（极端随机树）、`'gbr'`（梯度提升树）、`'hgb'`（直方图梯度提升 HistGradientBoosting）；可选 `'xgb'`、`'lgbm'`。
  * **产出内容**：`predictions.csv`（分类含各类别概率）、`feature_importance.csv`（MDI + Permutation 及排名）、`cv_scores.csv`、`run_manifest.json` + `run_report.md`（含 OOB 与树复杂度摘要）。

* [**03 - 时间序列基准模型 (3-time_series)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/3-time_series/README.md)
  * **可选模型 (`model_type`)**：`'arima'`、`'sarimax'`（支持季节项与外生特征）、`'ets'`（Holt-Winters 指数平滑）、`'naive'`（末值朴素与季节性朴素基准）。
  * **产出内容**：`predictions.csv`（含 80%/95% 置信带）、`future_forecast.csv`（可选）、`stationarity.csv`、`order_selection.csv`、`model_params.csv`、`run_manifest.json` + `run_report.md`（含 Ljung-Box 白噪声检验）。

* [**04 - 广义线性分类与正则化回归 (4-generalized_and_regularized_linear)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/4-generalized_and_regularized_linear/README.md)
  * **可选模型 (`model_type`)**：`'logistic'`（逻辑回归分类）、`'ridge'`（L2 岭回归）、`'lasso'`（L1 稀疏回归）、`'elasticnet'`（弹性网）、`'dummy'`（零规则对照基线）。
  * **产出内容**：`predictions.csv`（分类含概率）、`coefficients.csv`（含优势比 OR 与非零筛选标记）、`regularization_cv.csv`、`run_manifest.json` + `run_report.md`。

* [**05 - 无监督聚类与降维 (5-clustering_and_dim_reduction)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/5-clustering_and_dim_reduction/README.md)
  * **可选模型 (`model_type`)**：`'kmeans'`（K-Means 聚类）、`'hierarchical'`（凝聚层次聚类）、`'pca'`（主成分分析降维）。
  * **产出内容**：`cluster_assignments.csv` / `pca_scores.csv`、`cluster_profiles.csv`、`k_selection.csv` / `explained_variance.csv`、`loadings.csv`、`run_manifest.json` + `run_report.md`。

* [**06 - 综合评价与多准则决策 (6-evaluation_and_decision)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/6-evaluation_and_decision/README.md)
  * **可选模型 (`model_type`)**：`'entropy_topsis'`（熵权 TOPSIS）、`'critic_topsis'`（CRITIC TOPSIS）、`'ahp'`（层次分析法）、`'ahp_topsis'`（支持主客观组合）、`'gra'`（灰色关联分析）。
  * **产出内容**：`scores_and_ranks.csv`、`weights.csv`、`normalized_matrix.csv`、`sensitivity_perturbation.csv`、`run_manifest.json` + `run_report.md`。

* [**07 - 线性与混合整数精确规划 (7-linear_and_integer_programming)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/7-linear_and_integer_programming/README.md)
  * **可选模型 (`model_type`)**：`'lp'`（连续线性规划，含松弛界与对偶影子价格）、`'milp'`（混合整数与 0-1 规划）。
  * **产出内容**：`decisions.csv`、`constraints_slack.csv`、`shadow_prices.csv`、`rhs_sensitivity.csv`、`run_manifest.json` + `run_report.md`。

* [**08 - 图论与网络流 (8-graph_and_network)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/8-graph_and_network/README.md)
  * **可选模型 (`model_type`)**：`'shortest_path'`（最短路）、`'centrality'`（枢纽中心性）、`'max_flow'`（最大流最小割）、`'min_cost_flow'`（最小费用流）、`'mst'`（最小生成树）。
  * **产出内容**：`shortest_paths.csv` / `centrality_ranking.csv` / `edge_flows.csv` / `mst_edges.csv`、`node_metrics.csv`、`component_summary.csv`、`run_manifest.json` + `run_report.md`。

* [**09 - 元启发式优化与蒙特卡洛仿真 (9-metaheuristics_and_simulation)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/9-metaheuristics_and_simulation/README.md)
  * **可选模型 (`model_type`)**：`'ga'`（遗传算法，支持 `vector` 与 `permutation` 排列编码）、`'pso'`（粒子群优化）、`'sa'`（模拟退火）、`'monte_carlo'`（蒙特卡洛不确定性传播与 PRCC / Spearman / Sobol 近似全局敏感性分析）。
  * **产出内容**：`best_solution.csv` / `simulation_summary.csv`、`convergence_history.csv` / `sensitivity_ranking.csv`、`constraints_check.csv` / `samples_and_outputs.csv`、`seed_runs.csv`、`run_manifest.json` + `run_report.md`。

---

## 依赖配置

```bash
pip install -r coding/baseline/requirements.txt
```
核心依赖：`numpy`, `pandas`, `scipy`, `statsmodels`, `scikit-learn`, `networkx`（可选扩展：`xgboost`, `lightgbm`）。
