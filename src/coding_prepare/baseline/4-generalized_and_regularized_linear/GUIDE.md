# 04 - 广义线性分类与正则化回归指南 (GUIDE)

> 本文档面向 MCM/ICM 队员，说明**何时使用逻辑回归、Ridge/Lasso/ElasticNet 以及 Dummy 零规则基线**，以及如何解读 `coefficients.csv`、`regularization_cv.csv` 与 `run_manifest.json` 并写入论文。

---

## 一、 为什么需要这个 Baseline？（与 01 OLS 的分工）

| 问题场景 | `01-linear_regression` (OLS) 的局限 | `04` 的破局方案 |
| :--- | :--- | :--- |
| **目标是离散类别（0/1 或多分类）** | OLS 预测值可能超出 $[0, 1]$ 且方差非齐性 | 使用 **`'logistic'`** 输出严格概率 $P(Y=k \mid \mathbf{x})$ 与优势比 $\exp(\beta)$ |
| **VIF > 10（强多重共线性）** | $(X^\top X)^{-1}$ 病态，系数正负反转、方差暴涨 | 使用 **`'ridge'`**（L2 惩罚 $\lambda\|\beta\|_2^2$）压缩系数方差 |
| **特征过多、存在大量冗余噪音** | OLS 保留全部特征容易过拟合 | 使用 **`'lasso'`**（L1 惩罚 $\lambda\|\beta\|_1$）自动将无效特征系数压为 0 |
| **既共线又需要特征筛选** | 单独 L1 会随机二选一丢掉共线变量 | 使用 **`'elasticnet'`** 兼顾分组稳定与稀疏筛选 |
| **验证模型到底有没有学到真信号** | 缺少最低限度的对照标尺 | 使用 **`'dummy'`**（均值/先验众数）作为第 0 层底线 |

---

## 二、 关键数学原理与参数选择

### 1. Logistic 回归与优势比（Odds Ratio）
对于二分类 $Y \in \{0, 1\}$，设 $p = P(Y=1 \mid \mathbf{x})$：
$$\log\frac{p}{1-p} = \beta_0 + \mathbf{x}^\top \boldsymbol{\beta}, \qquad \text{OR}_j = \exp(\beta_j)$$
* **怎么解释 `odds_ratio_model_scale`**：当特征 $j$ 增加 1 个模型尺度单位（开启 `standardize=True` 时即 1 个标准差），事件发生的优势比（Odds）变为原来的 $\exp(\beta_j)$ 倍；$> 1$ 为正向促进风险/概率，$< 1$ 为抑制保护因素。
* **完全分离警告**：当特征能完美切分正负类时，无正则最大似然会发散；因此本模块默认带 L2 正则（通过交叉验证选 `C`），并可选在 `logit_p_value` 中尝试附带无正则显著性参考。

### 2. Ridge / Lasso / ElasticNet 惩罚目标
$$\min_{\beta_0, \boldsymbol{\beta}} \frac{1}{2n}\|y - \beta_0 - X\boldsymbol{\beta}\|_2^2 + \alpha \left( r\|\boldsymbol{\beta}\|_1 + \frac{1-r}{2}\|\boldsymbol{\beta}\|_2^2 \right)$$
* `ridge` 对应 $r=0$；`lasso` 对应 $r=1$；`elasticnet` 默认 $r=0.5$。
* **为什么必须开启 `standardize=True`**：L1/L2 惩罚按系数的绝对大小扣分，如果不把特征先标准化到同一尺度，单位小的特征系数天生偏大，会被正则化“误杀”。`coefficients.csv` 会同时给出标准化后的 `coef_model_scale` 和还原回原单位的 `coef_orig_scale`。

---

## 三、 输出文件解读与论文写作模板

1. **`analysis/regularization_cv.csv`**：记录每个候选超参（`alpha` 或 `C`）在训练集 K 折交叉验证下的得分（`neg_log_loss` 或 `neg_root_mean_squared_error`），`is_selected=True` 对应最终选定值，可直接用于论文解释超参选取的客观性。
2. **`analysis/coefficients.csv`**：
   * 对 `lasso / elasticnet`：`selected=True` 的特征即被筛选保留的核心驱动因子；
   * 对 `logistic`：重点报告 `coef_model_scale`、`odds_ratio_model_scale` 以及（若成功收敛）`logit_p_value`。

### 论文参考写作段落 (LaTeX / English)

> **逻辑回归基准表述**：
> "To establish an interpretable probabilistic classification baseline, we employ a regularized Logistic Regression model tuned via 5-fold stratified cross-validation over the inverse regularization strength $C$. Continuous predictors are standardized using training-split statistics to prevent scale-induced shrinkage bias. The resulting odds ratios ($\exp(\beta_j)$) quantify the multiplicative change in event odds per one-standard-deviation shift in each predictor."
>
> **正则化对抗共线性表述**：
> "Given the severe multicollinearity indicated by high Variance Inflation Factors ($\text{VIF} > 10$) in the OLS diagnostic, we introduce Ridge ($L_2$) and Lasso ($L_1$) regularized regression baselines with penalty strengths $\alpha$ selected via 5-fold cross-validation. While Ridge stabilizes coefficient estimates across correlated predictors, Lasso induces sparsity by shrinking redundant coefficients to zero, isolating the dominant drivers."
