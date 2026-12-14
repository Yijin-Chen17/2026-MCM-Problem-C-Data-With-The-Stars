# 02 - 树模型基准原理、选型与产物解读指南 (GUIDE)

> 本文档专为数学建模竞赛（MCM/ICM）的**建模手（Modeler）**与**论文手（Writer）**编写。旨在系统阐述树模型体系的数理统计原理、超参数剪枝依据、双轨特征重要性及产出文件解读方式，并提供可直接贴入 Overleaf 论文的 LaTeX 公式块与英文学术写作模板。

---

## 一、 树模型在数学建模中的本质与战略定位

### 1.1 它在数学上完成了什么？
不同于线性回归在特征空间中构建全局超平面（$Y = \mathbf{X}\boldsymbol{\beta} + \varepsilon$），树模型通过对自变量空间进行**递归二叉空间剖分（Recursive Binary Splitting）**，将输入空间划分为 $J$ 个互不重叠的超矩形区域 $R_1, R_2, \dots, R_J$：

$$f(\mathbf{x}) = \sum_{j=1}^J c_j \cdot \mathbb{I}(\mathbf{x} \in R_j)$$

* 在**回归任务**中，$c_j = \frac{1}{|R_j|} \sum_{i: \mathbf{x}_i \in R_j} y_i$ 为落入区域 $R_j$ 内所有样本的均值；
* 在**分类任务**中，$c_j = \arg\max_{k} \hat{p}_{jk}$ 为落入该区域样本占比最高的类别标签。

### 1.2 为什么必须在赛题中建立树模型基准（Baseline）？
1. **捕获全局非线性与高阶交互作用（Non-linear Interactions）**：现实经济、生态或物理系统极少呈现纯线性。树模型无需人工构造交叉项即可自动识别非线性阈值响应（如温度临界点、资源承载饱和点）。
2. **免除严格统计分布假设（Distribution-Free）**：树模型对特征尺度单调变换不敏感，对偏态具备更强鲁棒性，无需做正态性或方差齐性假设。
3. **作为进阶算法的“精度与可解释性锚点”**：通过切换 `model_type`（`'dt'`, `'rf'`, `'et'`, `'gbr'`）分目录产出结果，为后续评估模块横向对比以及与 XGBoost / 深度学习对比提供稳固基准。

---

## 二、 数理机理推导与四大可选模型 (`model_type`)

本脚本每次选择运行一种模型，并自动落盘至 `<output_dir>/<model_type>/`：

### 2.1 CART 单决策树 (`model_type='dt'`)
在每个内部节点选择最优特征 $j$ 与切分阈值 $s$，最大化子集纯度提升：
* **回归任务（均方误差最小化）**：
  $$\min_{j, s} \left[ \sum_{i: x_{ij} \le s} (y_i - \bar{y}_{R_1})^2 + \sum_{i: x_{ij} > s} (y_i - \bar{y}_{R_2})^2 \right]$$
* **分类任务（基尼不纯度 Gini Impurity）**：
  $$G(R) = 1 - \sum_{k=1}^K p_k^2$$
  最优切分最大化基尼增益：$\Delta G = G(R) - \frac{|R_1|}{|R|}G(R_1) - \frac{|R_2|}{|R|}G(R_2)$。适合作为最简单白盒对照组。

### 2.2 随机森林 (`model_type='rf'`) 与方差缩减定理
假设拥有 $B$ 棵经自助采样（Bootstrap）训练的树，单树方差为 $\sigma^2$，任意两棵树预测的皮尔逊相关系数为 $\rho$，则集成预测 $\bar{f}(\mathbf{x}) = \frac{1}{B}\sum_{b=1}^B T_b(\mathbf{x})$ 的总体方差为：

$$\operatorname{Var}\left(\bar{f}(\mathbf{x})\right) = \rho \sigma^2 + \frac{1 - \rho}{B}\sigma^2$$

当 $B \to \infty$ 时，第二项趋于 $0$，方差下限取决于**树间相关性 $\rho$**。随机森林每次分裂仅考察随机子集特征（如 `max_features='sqrt'`），从而降低 $\rho$、显著压低过拟合方差。

### 2.3 极端随机树 (`model_type='et'`) 与梯度提升树 (`model_type='gbr'`)
* **极端随机树 (`'et'`)**：在特征范围内随机抽取切分点而非贪心穷举最优阈值，进一步压缩方差且计算更快。
* **梯度提升树 (`'gbr'`)**：采用加法模型在前向函数空间迭代拟合负梯度伪残差：
  $$r_{im} = -\left[ \frac{\partial L(y_i, f(\mathbf{x}_i))}{\partial f(\mathbf{x}_i)} \right]_{f = f_{m-1}}$$
  通过连续小步迭代降低模型偏差（Bias），通常非线性拟合精度最高，但需注意控制深度防止过拟合。

---

## 三、 超参数调优与产出文件解读

### 3.1 抗过拟合超参数决策指南
树模型易在训练集过度记忆（Train 极高而 Val 骤降）。下游评估 `predictions.csv` 发现 `train` 与 `val` 泛化差距过大时，按以下规则调整：

| 超参数 | 调参方向 | 触发条件 | 数理权衡与决策依据 |
| :--- | :--- | :--- | :--- |
| **`max_depth`** | 从 `None` 限制为 $3 \sim 8$ | 下游发现 `train` 与 `val` 差距过大（严重过拟合） | 限制树最大深度，防止叶子节点细分到样本噪声。 |
| **`min_samples_leaf`** | 从 $2$ 调大至 $3 \sim 10$ | 样本量 $N < 500$ 或存在孤立极值 | 强制叶节点保留足够样本，平滑边界波动。 |
| **`n_estimators`** | 从 $100$ 增至 $150 \sim 300$ | 需进一步稳定集成表现时 | 对 RF/ET 增加树棵数可降低方差且不易过拟合（边际收益在 150~200 后放缓）。 |
| **`max_features`** | 维持 `'sqrt'` 或 $0.33 \sim 0.5$ | 特征数较多（$P > 10$）且有少数强特征垄断时 | 抑制强特征垄断分裂，提升弱特征参与度并降低树间相关性 $\rho$。 |

### 3.2 产出文件结构与意义 (`<output_dir>/<run_name>/`)

| 文件路径 | 核心字段与内容 | 如何解读与使用 |
| :--- | :--- | :--- |
| `predictions.csv` | `split` (`train/val/test`)、`sample_index`、`[id_col]`、`y_true`、`y_pred`、回归含 `residual`、分类含 `prob_<class>` | 交给下游评估模块计算 RMSE / MAE / $R^2$ 或 Accuracy / F1 / ROC-AUC，并按 `sample_index` 回溯定位误判样本 |
| `analysis/feature_importance.csv` | `feature`、`mdi_importance`、`rank_mdi`、`permutation_mean`、`permutation_std`、`rank_permutation`、`cumulative_ratio` | 双轨特征重要性排序与特征降维剪枝依据（见第四节） |
| `analysis/cv_scores.csv` | `fold`、`scoring`、`score` | 训练集 K 折交叉验证每折得分明细，观察均值与波动稳定性 |
| `run_manifest.json` | 机器可读总账：`dataset_profile` 目标/类别分布摘要、`oob_score`、`cv_mean/cv_std`、`tree_complexity_summary`、审查报告与用途索引 | 下游读取模型过程指标、复杂度摘要与输入审查警告 |
| `run_report.md` | 人类速览版中文运行摘要报告 | 快速查阅样本分布、过拟合复杂度参考与 Top 5 双轨特征 |

---

## 四、 特征重要性双轨互验机制

在美赛论文中，仅汇报单一重要性指标容易被质疑高基数偏置。本脚手架在 `analysis/feature_importance.csv` 中提供**双轨重要性互验**：

```mermaid
flowchart TD
    A["双轨特征重要性 (feature_importance.csv)"] --> B["MDI (mdi_importance)"]
    A --> C["Permutation (permutation_mean ± std)"]
    B --> B1["训练期节点不纯度减少总和"]
    B --> B2["可能偏向取值丰富的连续特征"]
    C --> C1["优先在验证集 val 上打乱单列重测"]
    C --> C2["直接量化模型泛化分数的真实跌落"]
    B1 & C2 --> D["双轨排序一致 -> 确认为核心支配因子"]
```

* **判定准则**：若某特征在 `mdi_importance` 和 `permutation_mean` 下均名列前茅，且 `permutation_std` 较小，可确信其为核心驱动因子；结合 `cumulative_ratio`（例如前 $k$ 个特征累计达 $85\%$）可为后续复杂模型提供特征剪枝依据。

---

## 五、 论文写作模板（Overleaf LaTeX 与学术英文）

### 5.1 数理模型描述段落 (Model Formulation)
可直接替换变量名后贴入论文 Method 部分：

```latex
\subsection{Tree-based Non-linear Baseline Formulation}
To capture potential non-linear relationships and high-order interaction effects without imposing restrictive distributional assumptions, we establish an ensemble tree-based baseline model. The decision space is recursively partitioned into $J$ terminal regions $\{R_j\}_{j=1}^J$. For an ensemble consisting of $B$ bootstrap-aggregated trees, the final continuous prediction $\hat{y}$ is formulated as:

\begin{equation}
    \hat{y}(\mathbf{x}) = \frac{1}{B} \sum_{b=1}^B \sum_{j=1}^{J_b} c_{bj} \cdot \mathbb{I}(\mathbf{x} \in R_{bj})
\end{equation}

where $R_{bj}$ denotes the $j$-th orthogonal hyper-rectangle partition of the $b$-th tree, and $c_{bj} = \frac{1}{|R_{bj}|} \sum_{i: \mathbf{x}_i \in R_{bj}} y_i$ represents the local empirical response. To mitigate correlation among individual estimators, feature subspace randomization is deployed with $m = \lfloor \sqrt{p} \rfloor$ candidate predictors evaluated at each split node.
```

### 5.2 多模型横向对比分析段落（基于各模型 `predictions.csv` 评估汇总与 `run_manifest.json`）

> "Across the candidate tree baselines evaluated on the identical validation and test splits, the Random Forest (RF) model demonstrates superior generalization capability over the single Decision Tree (DT), boosting the out-of-sample $R^2$ while diminishing the root mean square error (RMSE). The Out-Of-Bag (OOB) score exhibits a narrow discrepancy compared to the validation set performance, substantiating that the ensemble architecture successfully curbs overfitting. Furthermore, the 5-fold cross-validation stability test validates the operational robustness of the model across perturbed training folds."

### 5.3 特征重要性归因与政策建议段落（基于 `analysis/feature_importance.csv`）

> "To eliminate the potential bias inherent in conventional Mean Decrease in Impurity (MDI), we cross-examine predictor attribution via Permutation Feature Importance evaluated on the validation set across 5 random shuffling seeds. The variable \texttt{Feature\_A} emerges as the predominant driving factor in both MDI and permutation rankings, incurring a substantial performance plunge upon perturbation. This finding indicates that strategic resource allocation should primarily prioritize interventions addressing \texttt{Feature\_A} to achieve maximal systemic improvements."
