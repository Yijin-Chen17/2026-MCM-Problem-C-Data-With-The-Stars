# 06 - 综合评价与多准则决策指南 (GUIDE)

> 本文档面向 MCM/ICM 队员，系统梳理**熵权法、CRITIC、AHP 一致性检验、TOPSIS 与灰色关联分析（GRA）**的公式规范、选型逻辑、以及如何解读 `weights.csv` 与 `sensitivity_perturbation.csv` 撰写美赛论文。

---

## 一、 方法选型决策指南

| 方法 (`model_type`) | 权重来源 | 适用场景 | 核心优势 |
| :--- | :--- | :--- | :--- |
| **`'entropy_topsis'`** | 客观数据信息熵 | 数据样本较多、希望避免主观拍脑袋打分 | 离散度越大的指标权重越高，抗人为争议 |
| **`'critic_topsis'`** | 客观变异性 $\times$ 冲突度 | 指标之间存在明显相关性/重复信息时 | 比熵权法多考虑了指标间的相关冲突度，抑制共线指标重复计权 |
| **`'ahp'`** / **`'ahp_topsis'`** | 专家成对比较矩阵（支持主客观组合） | 有领域常识或专家先验偏好（如安全权重必须高于成本） | 通过 $CR < 0.10$ 检验主观逻辑自洽，结合熵权可兼顾主观与客观 |
| **`'gra'`** | 熵权或等权 | 样本量极小（如仅 $4 \sim 10$ 年或几个方案），分布未知 | 不要求大样本分布，衡量与理想曲线的几何形态贴近度 |

---

## 二、 核心数学公式与一致口径

### 1. 熵权法（Entropy Weight Method）
正向化后映射至 $[\varepsilon, 1]$（$\varepsilon = 10^{-4}$ 防 $\ln 0$），计算第 $j$ 个指标的比重 $p_{ij} = \tilde{x}_{ij}/\sum_{i=1}^m \tilde{x}_{ij}$、信息熵 $e_j$ 与权重 $w_j$：
$$e_j = -\frac{1}{\ln m}\sum_{i=1}^m p_{ij}\ln p_{ij}, \qquad w_j = \frac{1 - e_j}{\sum_{k=1}^q (1 - e_k)}$$

### 2. AHP 一致性检验
对 $q\times q$ 正互反判断矩阵 $A$ 求最大特征值 $\lambda_{\max}$ 及对应归一化特征向量 $\mathbf{w}$：
$$CI = \frac{\lambda_{\max} - q}{q - 1}, \qquad CR = \frac{CI}{RI_q}$$
当 **$CR < 0.10$** 时认为通过一致性检验；若 $CR \ge 0.10$，需修正判断矩阵中自相矛盾的相对重要性打分。

### 3. TOPSIS 理想解距离与贴近度
基于正向化规范矩阵 $R=(r_{ij})$（默认向量规范化 $r_{ij}=x^+_{ij}/\sqrt{\sum_i (x^+_{ij})^2}$），正负理想解 $r_j^+ = \max_i r_{ij}$、$r_j^- = \min_i r_{ij}$：
$$D_i^+ = \sqrt{\sum_{j=1}^q w_j (r_{ij} - r_j^+)^2}, \quad D_i^- = \sqrt{\sum_{j=1}^q w_j (r_{ij} - r_j^-)^2}, \quad C_i = \frac{D_i^-}{D_i^+ + D_i^-}$$

---

## 三、 敏感性分析与论文写作模板

本模块会自动生成 `analysis/sensitivity_perturbation.csv`：
* 若各权重 $\pm 10\%$ 扰动下的 `spearman_rho > 0.90` 且 `top1_changed = False`，即可有力证明评价体系对权重轻微波动高度稳健！

### 论文参考写作段落 (English / LaTeX)

> "To establish an objective and reproducible multi-criteria evaluation baseline, we orient all benefit, cost, and interval indicators into a unified $[0, 1]$ scale and compute indicator weights via the Entropy Weight Method (or combined AHP-Entropy weighting with $CR < 0.10$). Entities are then ranked by TOPSIS relative closeness $C_i = D_i^- / (D_i^+ + D_i^-)$. Furthermore, a one-at-a-time $\pm 10\%$ weight perturbation sensitivity test yields Spearman rank correlations consistently exceeding $0.95$, confirming that the derived rankings are robust against moderate weighting fluctuations."
