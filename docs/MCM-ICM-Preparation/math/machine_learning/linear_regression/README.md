# 线性回归与正则化（Linear Regression and Regularization）

## 应用场景

当响应变量连续，目标是估计特征与响应的线性条件均值关系或建立可解释基线时，最小二乘法（OLS）是常用起点。可通过特征变换、交互项和多项式项表达预先假设的非线性。

## 优势与局限

- **优势**：目标函数凸且易求解；系数含义直接；有成熟的统计推断和诊断工具。
- **局限**：异常点可强烈影响拟合；高度共线时系数不稳定；标准误推断依赖误差假设；预测关联本身不能证明因果。

## 模型与最小二乘推导

设有 $n$ 个样本、$p$ 个特征。第 $i$ 个样本的响应为 $y_i$，特征向量为 $\mathbf{x}_i\in\mathbb{R}^p$，模型为

$$y_i=\beta_0+\mathbf{x}_i^{\mathsf T}\boldsymbol{\beta}+\varepsilon_i,\qquad i=1,\ldots,n.$$

这里 $\beta_0$ 是截距，$\boldsymbol{\beta}=(\beta_1,\ldots,\beta_p)^{\mathsf T}$ 是特征系数，$\varepsilon_i$ 是误差。令 $X\in\mathbb{R}^{n\times p}$ 的第 $i$ 行为 $\mathbf{x}_i^{\mathsf T}$，并将截距并入设计矩阵和参数向量：

$$Z=[\mathbf{1}\;X],\qquad \boldsymbol{\theta}=(\beta_0,\boldsymbol{\beta}^{\mathsf T})^{\mathsf T},\qquad \mathbf{y}=Z\boldsymbol{\theta}+\boldsymbol{\varepsilon}.$$

普通最小二乘（OLS）选择使残差平方和最小的参数。对目标函数求梯度并令其为零，得到

$$\begin{aligned}
\widehat{\boldsymbol{\theta}}&=\arg\min_{\boldsymbol{\theta}}\|\mathbf{y}-Z\boldsymbol{\theta}\|_2^2,\\
\nabla_{\boldsymbol{\theta}}\|\mathbf{y}-Z\boldsymbol{\theta}\|_2^2&=-2Z^{\mathsf T}(\mathbf{y}-Z\boldsymbol{\theta})=\mathbf{0},\\
Z^{\mathsf T}Z\widehat{\boldsymbol{\theta}}&=Z^{\mathsf T}\mathbf{y}.
\end{aligned}$$

最后一行称为正规方程。当 $Z$ 满列秩时，解唯一：

$$\widehat{\boldsymbol{\theta}}=(Z^{\mathsf T}Z)^{-1}Z^{\mathsf T}\mathbf{y}.$$

若 $\mathbb{E}[\boldsymbol{\varepsilon}\mid Z]=\mathbf{0}$ 且 $\operatorname{Var}(\boldsymbol{\varepsilon}\mid Z)=\sigma^2I$，则估计量条件无偏，协方差为 $\sigma^2(Z^{\mathsf T}Z)^{-1}$。当 $n>p+1$ 时，可用 $\widehat{\sigma}^2=\|\mathbf{y}-Z\widehat{\boldsymbol{\theta}}\|_2^2/(n-p-1)$ 估计误差方差；精确的小样本 $t/F$ 推断通常还需正态误差假设。

在条件均值模型成立时，$\beta_j$ 表示其他特征固定、$x_j$ 增加一单位时条件均值的变化；变量经过变换后，需按变换后的尺度解释。

## 正则化（Regularization）

当特征高度相关或特征数相对样本数较多时，普通最小二乘估计可能方差较大。正则化在残差平方和之外加入系数惩罚。沿用上面的符号，仅惩罚特征系数 $\boldsymbol{\beta}$，不惩罚截距 $\beta_0$；通常先标准化特征，再通过交叉验证选择 $\lambda\geq0$。

**L1  Regularization (Lasso)**：

$$(\widehat{\beta}_0,\widehat{\boldsymbol{\beta}})=\arg\min_{\beta_0,\boldsymbol{\beta}}\left\{\|\mathbf{y}-\beta_0\mathbf{1}-X\boldsymbol{\beta}\|_2^2+\lambda\|\boldsymbol{\beta}\|_1\right\}.$$

$L_1$ 惩罚可使部分系数精确为零，产生稀疏解并执行特征选择；强相关变量之间的选择可能不稳定。

**L2 Regularization (Ridge)**：

$$(\widehat{\beta}_0,\widehat{\boldsymbol{\beta}})=\arg\min_{\beta_0,\boldsymbol{\beta}}\left\{\|\mathbf{y}-\beta_0\mathbf{1}-X\boldsymbol{\beta}\|_2^2+\lambda\|\boldsymbol{\beta}\|_2^2\right\}.$$

令 $X_c$ 和 $\mathbf{y}_c$ 分别为按列中心化后的特征矩阵和响应向量。当 $\lambda>0$ 时，岭回归的系数解为

$$\widehat{\boldsymbol{\beta}}=(X_c^{\mathsf T}X_c+\lambda I)^{-1}X_c^{\mathsf T}\mathbf{y}_c,\qquad \widehat{\beta}_0=\bar y-\bar{\mathbf{x}}^{\mathsf T}\widehat{\boldsymbol{\beta}}.$$

岭惩罚将系数向零收缩，常能降低方差，但通常不会把系数精确压为零。

| 对比维度 | L1 正则化 (L1 Regularization) | L2 正则化 (L2 Regularization) |
| --- | --- | --- |
| **惩罚项公式** | $\lambda\sum_{j=1}^{p}\lvert\beta_j\rvert$ | $\lambda\sum_{j=1}^{p}\beta_j^2$ |
| **常见别名 / 模型** | Lasso 回归（Lasso Regression） | 岭回归（Ridge Regression） |
| **惩罚项导数** | $\lambda\operatorname{sign}(\beta_j)$；零处不可导 | $2\lambda\beta_j$ |
| **对系数的影响** | 可将部分系数压为零 | 连续收缩系数，通常不使其恰好为零 |
| **几何约束区域** | 菱形 / 超多面体（有尖角，易在坐标轴处相交） | 圆形 / 超球体（平滑无棱角，切点多在非零处） |
| **特征选择能力** | 可产生稀疏解，选择一部分特征 | 通常保留所有特征 |
| **可导性与优化** | 零处不可导，可用坐标下降等方法 | 平滑可导，$\lambda>0$ 时有闭式解 |
| **典型适用场景** | 希望得到稀疏、较易解释的模型 | 特征相关或多数特征都有一定作用 |

## 相关方法与诊断

- **加权最小二乘（Weighted Least Squares, WLS）**：已知或可估计不同观测的误差方差时，最小化 $\sum_i w_i(y_i-\beta_0-\mathbf{x}_i^{\mathsf T}\boldsymbol{\beta})^2$。
- **正则化强度选择**：使用仅在训练集内进行的 K 折交叉验证，或对时序数据使用滚动验证；先标准化各特征，并将变换拟合限制在每个训练折内，避免数据泄漏。
- **残差诊断**：检查线性形式、异方差、自相关、异常影响点与共线性；若标准误受异方差影响，可考虑稳健标准误或 WLS。
- 用 $R^2$ 衡量样本拟合比例不等同于预测能力，样本外验证应按数据结构切分。

## 参考文献与 BibTeX

Gauss, C. F. (1809). *Theoria motus corporum coelestium*. [数字馆藏记录](https://archive.org/details/theoriamotuscorp00gaus)；Hoerl, A. E., & Kennard, R. W. (1970). Ridge Regression: Biased Estimation for Nonorthogonal Problems. *Technometrics*, 12(1), 55–67. [DOI](https://doi.org/10.1080/00401706.1970.10488634)；Tibshirani, R. (1996). Regression Shrinkage and Selection via the Lasso. *Journal of the Royal Statistical Society: Series B*, 58(1), 267–288. [DOI](https://doi.org/10.1111/j.2517-6161.1996.tb02080.x)

```bibtex
@book{Gauss1809TheoriaMotus,
  author    = {Gauss, Carl Friedrich},
  title     = {Theoria Motus Corporum Coelestium in Sectionibus Conicis Solem Ambientium},
  year      = {1809},
  publisher = {F. Perthes and I. H. Besser},
  address   = {Hamburg}
}
```

```bibtex
@article{HoerlKennard1970Ridge,
  author  = {Hoerl, Arthur E. and Kennard, Robert W.},
  title   = {Ridge Regression: Biased Estimation for Nonorthogonal Problems},
  journal = {Technometrics},
  volume  = {12},
  number  = {1},
  pages   = {55--67},
  year    = {1970},
  doi     = {10.1080/00401706.1970.10488634}
}

@article{Tibshirani1996Lasso,
  author  = {Tibshirani, Robert},
  title   = {Regression Shrinkage and Selection via the Lasso},
  journal = {Journal of the Royal Statistical Society: Series B},
  volume  = {58},
  number  = {1},
  pages   = {267--288},
  year    = {1996},
  doi     = {10.1111/j.2517-6161.1996.tb02080.x}
}
```
