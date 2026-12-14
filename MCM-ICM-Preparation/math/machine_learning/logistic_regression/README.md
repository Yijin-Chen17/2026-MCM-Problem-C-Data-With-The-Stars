# Logistic 回归（Logistic Regression）

## 应用场景

用于二分类响应的概率建模，例如事件是否发生、方案是否达标。模型输出 $P(Y=1\mid\mathbf{x})$，可依据业务损失设定分类阈值；阈值不必固定为 $0.5$。

## 优势与局限

- **优势**：概率输出可解释；系数可转为优势比；估计目标为凸的负对数似然，便于求解；可加入 $L_1/L_2$ 正则化。
- **局限**：对数优势与特征线性关系是假设；对强共线、分离和小样本敏感；决策边界通常为线性；分类阈值与类别不平衡需单独处理。

## 模型推导与 notation

令 $Y_i\in\{0,1\}$，$\mathbf{x}_i$ 为解释变量，$p_i=P(Y_i=1\mid\mathbf{x}_i)$。Logistic 回归假设 logit 概率与特征线性：

$$\log\frac{p_i}{1-p_i}=\beta_0+\mathbf{x}_i^{\mathsf T}\boldsymbol{\beta},\qquad p_i=\frac{1}{1+\exp[-(\beta_0+\mathbf{x}_i^{\mathsf T}\boldsymbol{\beta})]}.$$

基于 Bernoulli 似然，参数通过最大化对数似然（等价于最小化二元交叉熵）估计：

$$\ell(\boldsymbol{\beta})=\sum_{i=1}^{n}\left[y_i\log p_i+(1-y_i)\log(1-p_i)\right],\qquad \widehat{\boldsymbol{\beta}}=\arg\max_{\boldsymbol{\beta}}\ell(\boldsymbol{\beta}).$$

系数 $\beta_j$ 对应其他特征固定时 $x_j$ 每增加一单位，log-odds 的变化；$\exp(\beta_j)$ 是对应优势比（odds ratio）。这不是概率本身固定增加 $\beta_j$，概率变化还取决于基准概率。

## 相关方法与诊断

- **正则化 Logistic 回归**：在负对数似然上加 $\lambda\|\beta\|_2^2$（Ridge）或 $\lambda\|\beta\|_1$（Lasso）；通常不惩罚截距，连续特征应先标准化。
- **阈值与不平衡类别**：按误报/漏报代价或验证集 ROC/PR 曲线选择阈值；可报告 AUC、PR-AUC、灵敏度、特异度和校准情况。
- **完全分离**：若特征可完全区分两类，普通最大似然估计可能发散；可用正则化或 Firth 偏差修正。
- 评估概率时采用适当校准图和 Brier score；只报准确率可能掩盖少数类失败。

## 参考文献与 BibTeX

Cox, D. R. (1958). The Regression Analysis of Binary Sequences. *Journal of the Royal Statistical Society: Series B*, 20(2), 215–232. [DOI](https://doi.org/10.1111/j.2517-6161.1958.tb00292.x)

```bibtex
@article{Cox1958BinarySequences,
  author  = {Cox, D. R.},
  title   = {The Regression Analysis of Binary Sequences},
  journal = {Journal of the Royal Statistical Society: Series B (Methodological)},
  volume  = {20},
  number  = {2},
  pages   = {215--232},
  year    = {1958},
  doi     = {10.1111/j.2517-6161.1958.tb00292.x}
}
```
