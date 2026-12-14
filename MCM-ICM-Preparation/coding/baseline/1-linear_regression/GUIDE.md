# 01 - 线性回归基准模型原理、选型与产物解读指南 (GUIDE)

> 本文档专为数学建模竞赛（MCM/ICM）队员编写。旨在解答：**为什么用线性回归、可选参数怎么选、Baseline 产出的 `predictions.csv` / `analysis/*.csv` / `run_manifest.json` / `run_report.md` 该怎么看、以及如何基于这些数据撰写论文论述**。

---

## 目录
1. [线性回归在美赛中的本质与定位](#一-线性回归在美赛中的本质与定位)
2. [关键参数决策与选型指南（怎么选？为什么这样选？）](#二-关键参数决策与选型指南怎么选为什么这样选)
   - [2.1 模型选择 (model_type: 'ols' vs 'rlm')](#21-模型选择-model_type)
   - [2.2 特征缩放模式 (feature_scaling)](#22-特征缩放模式-feature_scaling)
   - [2.3 因变量变换模式 (target_transform — 特别保留机制)](#23-因变量变换模式-target_transform)
   - [2.4 结构拓展项 (add_polynomial 与 add_interactions)](#24-结构拓展项-add_polynomial-与-add_interactions)
3. [输出文件与诊断指标如何解读？](#三-输出文件与诊断指标如何解读)
   - [3.1 产出的文件清单与用途映射](#31-产出的文件清单与用途映射)
   - [3.2 模型整体统计与 LINE 四大检验 (run_manifest.json)](#32-模型整体统计与-line-四大检验)
   - [3.3 系数表与多重共线性表解读 (analysis/coefficients.csv & vif.csv)](#33-系数表与多重共线性表解读)
4. [下游诊断分析与论文写作参考话术](#四-下游诊断分析与论文写作参考话术)

---

## 一、 线性回归在美赛中的本质与定位

### 1. 它在数学上干了什么？
线性回归通过普通最小二乘法（OLS），在自变量空间中寻找一个超平面：
$$Y = \beta_0 + \beta_1 X_1 + \beta_2 X_2 + \dots + \beta_p X_p + \varepsilon$$
使得所有样本点到该超平面的垂直距离平方和（残差平方和 RSS）达到全局最小。

### 2. 它在美赛中的双重使命
1. **树立基准（Baseline Anchor）**：在论文第 3 节给出一个可解释、有严谨统计检验的精度底线，用来量化后续进阶模型（树模型、XGBoost、神经网络）到底提升了多少。
2. **机理分析与政策建议（Policy Making）**：复杂机器学习模型偏黑盒，而线性回归的每个系数 $\beta$ 都直接代表“边际效应”（自变量每增加 1 个单位，目标平均变化多少），是向评委（决策者）撰写政策建议的有力抓手。

---

## 二、 关键参数决策与选型指南（怎么选？为什么这样选？）

> **上游职责说明**：数据划分（`train / val / test`）与通用清洗、编码、缩尾应优先在 `coding/preprocessing/` 中完成，再将划分好的 CSV 或 DataFrame 传入本 Baseline。

### 2.1 模型选择 (`model_type`)
* **`'ols'`（默认，普通最小二乘）**：标准高斯-马尔可夫框架，提供完整的 $F$ 检验、$R^2$、AIC/BIC 以及预测的均值置信区间（`ci_lower/upper`）与单点预测区间（`pi_lower/upper`）。
* **`'rlm'`（Huber 稳健线性回归）**：当输入审查提示存在较多离群点（`OUTLIERS_DETECTED`）且业务上不能删点时使用，通过 Huber 损失降低极端残差权重，防止回归超平面被少数异常点拽偏。

### 2.2 特征缩放模式 (`feature_scaling`)
默认值为 `None`（假定特征已在上游完成必要预处理）。若需在模型内部做无泄露缩放（仅在 `train` 上拟合，再应用到 `val/test`），可选：

| 选项名称 | 数学原理 | 何时选择它？（适用场景） | 为什么这样选？（深层理由） |
| :--- | :--- | :--- | :--- |
| **`None`** *(默认)* | 不做缩放 | 已在上游完成缩放，或所有自变量拥有相同物理单位 | 保留系数 $\beta$ 的原始物理增量单位，直接可解释。 |
| **`'zscore'`** | $z = \frac{x - \mu}{\sigma}$ | 自变量量纲相差悬殊且需稳定数值求解时 | 将所有特征转换为均值 0、标准差 1 的无量纲变量。 |
| **`'minmax'`** | $x' = \frac{x - x_{\min}}{x_{\max} - x_{\min}}$ | 数据严格有界，或需要与 TOPSIS、熵权法综合评价联动时 | 将数值限制在 $[0, 1]$ 之间。 |
| **`'robust'`** | $x' = \frac{x - \text{Median}}{\text{IQR}}$ | 数据中存在不能删除的极端异常值 | 中位数和四分位距（IQR）对极值不敏感。 |
| **`'centering'`** | $x' = x - \mu$ | 引入二次项 $X^2$ 或交互项 $X_i X_j$ 时 | 只减均值不除标准差，切断变量与高阶项之间的共线性。 |

> **提示**：无论 `feature_scaling` 选什么，`analysis/coefficients.csv` 都会额外输出一份基于 z-score 标准化的 **`std_beta`**，用于公平排序对比各特征的相对驱动力强弱。

### 2.3 因变量变换模式 (`target_transform`)
**【特别保留机制】**：与纯前置特征预处理不同，因变量 $Y$ 的变换直接决定预测输出尺度。本模块仅在 `train` 上拟合平移量 `target_shift_` 与幂参数 `boxcox_lambda_`，在拟合建模后自动对 `predictions.csv` 中的 `y_pred` 及区间做**精确逆变换还原**，确保下游评估模块拿到的永远是**真实物理量纲**的预测值！

| 选项名称 | 数学变换 | 何时选择它？（适用场景） | 为什么这样选？（深层理由） |
| :--- | :--- | :--- | :--- |
| **`None`** *(默认)* | 保持原始 $Y$ | 因变量分布相对均匀对称，无严重偏态 | 最直接，系数直接对应真实物理增量。 |
| **`'log'`** | $Y^* = \ln(Y + c)$ | **严重右偏、长尾分布，或横跨多个数量级**（GDP、人口、碳排放等） | 1. 压缩长尾，将指数增长转化为线性关系；<br>2. 缓解异方差（误差随数值增大而扩大的喇叭口）；<br>3. 赋予经济学“弹性（Elasticity）”解释。 |
| **`'boxcox'`** | $Y^{(\lambda)} = \frac{(Y+c)^\lambda - 1}{\lambda}$ | 残差无论如何都通不过正态性检验 | 算法通过**最大似然估计（MLE）自适应寻找最佳 $\lambda$**，让残差尽可能逼近正态分布。 |
| **`'sqrt'`** | $Y^* = \sqrt{Y + c}$ | **离散计数型数据**（如事故次数、奖牌数） | 计数数据常见方差随均值增大，平方根是经典的方差稳定化变换。 |

### 2.4 结构拓展项 (`add_polynomial` 与 `add_interactions`)
* **`add_polynomial=True`（二次项 $X^2$）**：当你判断存在**抛物线趋势（U 型或倒 U 型拐点）**或**边际效益递减**（如环境库兹涅茨曲线 EKC）时开启。程序会在计算前自动用训练集均值中心化，缓解共线性。
* **`add_interactions=True`（交互项 $X_i \cdot X_j$）**：当两个自变量存在**“协同效应”**（A 的作用强度依赖于 B 的水平）时开启。特征数量较多（$>8$）时慎用，以免特征组合数暴增。

---

## 三、 输出文件与诊断指标如何解读？

运行 `runner.run()` 后，全部产出保存在 `<output_dir>/<run_name>/`（默认 `run_name = model_type`）：

### 3.1 产出的文件清单与用途映射

| 文件路径 | 核心内容 | 下游主要用途 |
| :--- | :--- | :--- |
| `predictions.csv` | 按 `split` 区分 `train / val / test`；包含 `sample_index`、`[id_col]`、`y_true`、`y_pred`、`residual`、`ci_lower/upper`、`pi_lower/upper` | 交给独立评估模块算 RMSE / MAE / $R^2$、按 `sample_index` 回溯原表做误差切片、绘制实际 vs 预测与残差/Q-Q 图 |
| `analysis/coefficients.csv` | `feature`、`coef`、`std_err`、`t_stat`、`p_value`、`significance`（`***`/`**`/`*`）、`ci_lower/upper`、`std_beta`、`abs_std_beta` | 筛选统计显著变量、对比标准化驱动力强弱、绘制特征重要性图、生成回归三线表 |
| `analysis/vif.csv` | 各特征降序排列的方差膨胀因子 `vif` | 诊断多重共线性并决定是否剔除冗余变量 |
| `run_manifest.json` | 机器可读总账：输入源与目标分布摘要 `dataset_profile`、配置、审查报告 `audit_report`、`intrinsic_diagnostics`（LINE 检验与模型整体统计量）与下游用途指引 | 下游脚本自动解析配置、数据分布漂移与模型内生诊断指标 |
| `run_report.md` | 人类速览版中文运行摘要报告 | 快速查阅运行概览、审查警告、LINE 结论与 Top 驱动特征 |

### 3.2 模型整体统计与 LINE 四大检验 (`run_manifest.json` → `intrinsic_diagnostics`)

1. **训练集模型整体指标（仅 `ols` 输出）**：
   * `r2_train_model_scale` / `adj_r2_train_model_scale`：训练集解释方差比例。若 $R^2$ 远高于 Adj. $R^2$，说明塞入了无效特征。
   * `f_statistic` / `f_pvalue`：$p < 0.05$（理想 $< 0.001$）说明模型所有特征整体联合显著。
   * `aic` / `bic`：模型信息准则，用于同尺度模型间比选精简度（越低越好）。
   *(注：验证集/测试集上的物理尺度 RMSE、MAE、$R^2$ 统一由下游评估模块读取 `predictions.csv` 计算。)*
2. **LINE 四大数理统计检验**：
   * **`durbin_watson`（残差自相关）**：理想区间 $[1.8, 2.2]$。若远小于 $1.5$，说明残差存在正自相关（常见于时序数据），提示需改用 `3-time_series` 或引入滞后项。
   * **`breusch_pagan_pvalue`（异方差检验）**：`$p > 0.05$` 合格（满足同方差假设）。若 `$p < 0.05$`，可开启 `target_transform='log'` 或改选 `model_type='rlm'`。
   * **`jarque_bera_pvalue`（残差正态性检验）**：`$p > 0.05$` 合格（残差服从正态分布，$t$ 检验与置信区间可信）。若 `$p < 0.05$`，可尝试 `target_transform='boxcox'`。
   * **`max_vif`（多重共线性检验）**：`$< 5$` 极佳，`$< 10$` 可接受。若 `> 10`，去 `analysis/vif.csv` 定位排名最靠前的冗余特征剔除或做正则化/树模型升级。

### 3.3 系数表与多重共线性表解读 (`analysis/coefficients.csv` & `vif.csv`)
* 在 `coefficients.csv` 中，先看 **`p_value < 0.05`** 确认哪些变量具有统计显著性，再看 **`abs_std_beta`** 排序识别核心驱动因素，结合 **`coef` 正负号**判断促进还是抑制作用。
* 若某特征 `vif > 10`（如 `Total_GDP` 与 `Industrial_Output`），说明信息高度重叠，可考虑删掉其一。

---

## 四、 下游诊断分析与论文写作参考话术

以下英文句式可直接配合下游独立评估/制图结果贴入论文（注意对应真实计算出的数值与图表编号）：

* **模型整体显著性与预测吻合度（基于 `predictions.csv` 绘图/评估后）**：
  > *“Figure 1 illustrates the actual versus predicted values on the test set. The scatter points are tightly clustered along the 45-degree reference line ($y = x$), demonstrating that the baseline model captures the predominant linear variation across the entire data spectrum without systematic bias.”*
* **残差同方差性与线性假设验证（基于 `predictions.csv` 残差与 `breusch_pagan_pvalue`）**：
  > *“As depicted in Figure 2, the residuals are symmetrically and randomly distributed around the horizontal zero axis within a constant bandwidth, and the Breusch-Pagan test yields $p > 0.05$, confirming the validity of the homoscedasticity and linearity assumptions.”*
* **残差正态性验证（基于 `predictions.csv` 残差 Q-Q 图与 `jarque_bera_pvalue`）**：
  > *“The Normal Q-Q plot and Jarque-Bera test ($p > 0.05$) demonstrate that the empirical residual quantiles align well with the theoretical normal distribution, indicating that the normality assumption holds true.”*
* **核心驱动因子排序与政策启示（基于 `analysis/coefficients.csv` 的 `std_beta`）**：
  > *“Using standardized regression coefficients ($\beta$), Feature A ($\beta = 0.68, p < 0.001$) and Feature B ($\beta = 0.42, p < 0.01$) serve as the primary positive drivers of the target outcome, whereas Feature C ($\beta = -0.31, p < 0.05$) exhibits a pronounced inhibitory effect.”*
