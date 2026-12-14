# 分布检验（Distribution Tests）

## 应用场景

当模型或推断方法要求多元正态性时，可对独立观测的多变量数据检验这一假设。下面三种方法的原假设均为数据来自某个均值和正定协方差未知的多元正态分布；备择假设为不服从该分布。每个变量分别通过单变量正态性检验，并不能保证联合分布为多元正态。

设 $\mathbf{x}_1,\ldots,\mathbf{x}_n$ 为独立同分布的 $p$ 维观测，$\bar{\mathbf{x}}$ 为样本均值，$S=n^{-1}\sum_i(\mathbf{x}_i-\bar{\mathbf{x}})(\mathbf{x}_i-\bar{\mathbf{x}})^{\mathsf T}$ 为样本协方差矩阵，且 $S$ 可逆。记

$$a_{ij}=(\mathbf{x}_i-\bar{\mathbf{x}})^{\mathsf T}S^{-1}(\mathbf{x}_j-\bar{\mathbf{x}}),\qquad D_i=a_{ii}.$$

$D_i$ 是观测到样本中心的平方[马氏距离](../distance/README.md)。以下近似基于固定维数、大样本；软件可能采用不同协方差分母或有限样本修正，应查看其说明。

## Mardia 偏度检验（Mardia Skewness Test）

多元样本偏度及其渐近检验统计量为

$$b_{1,p}=\frac{1}{n^2}\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}^{3},\qquad T_s=\frac{n b_{1,p}}{6}.$$

在原假设下，$T_s$ 渐近服从自由度为 $p(p+1)(p+2)/6$ 的卡方分布，使用右尾 $p$ 值。显著结果提示与多元正态不一致的偏度；不显著不能排除其他形式的非正态。小样本可考虑有限样本修正或在原假设下模拟校准。

## Mardia 峰度检验（Mardia Kurtosis Test）

多元样本峰度及其标准化统计量为

$$b_{2,p}=\frac{1}{n}\sum_{i=1}^{n}D_i^2,\qquad Z_k=\frac{b_{2,p}-p(p+2)}{\sqrt{8p(p+2)/n}}.$$

在原假设下，$Z_k$ 渐近服从标准正态分布，通常进行双侧检验。正值或负值分别表示峰度统计量高于或低于正态参考值；不应仅凭这个数将偏离归因于某一个变量。峰度对远离中心的点尤其敏感，异常值和小样本会影响结果。

## Henze–Zirkler 检验

Henze–Zirkler（HZ）检验基于经验特征函数与拟合多元正态分布特征函数之间的加权差异，综合检测分布形状偏离。统计量越大，对正态性的反证越强；实际应用通常使用软件给出的零分布近似及右尾 $p$ 值。它不直接指出偏离来自偏度、峰度还是其他形状，因此可与 Mardia 统计量和图形诊断配合解释。

## 使用与报告

- 先检查独立性、缺失值、样本量及协方差矩阵是否可逆。$n\le p$ 时上述样本协方差必然奇异；即使 $n>p$，共线性也可能导致奇异或估计不稳定。时间序列和聚类样本不能直接套用独立样本的零分布。
- 例如在显著性水平 $\alpha=0.05$ 下，若偏度检验 $p=0.02$、峰度检验 $p=0.30$，则偏度检验拒绝多元正态性，峰度检验未拒绝；后者不证明峰度正常或总体服从正态分布。若同时依据多个检验作决策，应事先考虑多重检验。
- 报告样本量、变量数、检验名称、统计量、$p$ 值、显著性水平及软件和修正方法。结合图形、异常值检查和实际模型需求判断；大样本可能检测出实际影响很小的偏离，小样本则可能缺乏检验力。

## 参考文献

Mardia, K. V. (1970). Measures of Multivariate Skewness and Kurtosis with Applications. *Biometrika*, 57(3), 519–530. [DOI](https://doi.org/10.1093/biomet/57.3.519)

Henze, N., & Zirkler, B. (1990). A Class of Invariant Consistent Tests for Multivariate Normality. *Communications in Statistics - Theory and Methods*, 19(10), 3595–3617. [DOI](https://doi.org/10.1080/03610929008830400)

Korkmaz, S., Goksuluk, D., & Zararsiz, G. (2014). MVN: An R Package for Assessing Multivariate Normality. *The R Journal*, 6(2), 151–162. [全文](https://journal.r-project.org/articles/RJ-2014-031/)
