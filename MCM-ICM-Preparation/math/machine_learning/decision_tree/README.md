# 决策树（Decision Tree / CART）

## 应用场景

决策树通过一系列 if–then 分裂规则进行分类或回归，适合需要可视化规则、阈值和非线性分段关系的表格数据。CART（Classification and Regression Trees）可用于分类树和回归树。

## 优势与局限

- **优势**：规则直观；可拟合非线性和变量交互；不要求特征标准化；能处理分类与回归任务。
- **局限**：单棵树方差较高、对训练样本扰动敏感；深树易过拟合；贪心分裂通常不求得全局最优树；树外推能力弱。

## 递归划分与分裂准则

设节点 $A$ 包含样本集合 $S_A$，候选特征与切分值将其划分为子节点 $A_L,A_R$。CART 在每个节点选择使加权不纯度下降最大的切分：

$$\Delta I=I(A)-\frac{|S_{A_L}|}{|S_A|}I(A_L)-\frac{|S_{A_R}|}{|S_A|}I(A_R).$$

分类任务常用 Gini 不纯度 $I_G(A)=1-\sum_{k=1}^{K}p_{k\mid A}^2$，其中 $p_{k\mid A}$ 是节点内类别 $k$ 的比例；也可使用熵 $I_H(A)=-\sum_kp_{k\mid A}\log p_{k\mid A}$。回归任务可用节点均方误差：

$$I_R(A)=\frac{1}{|S_A|}\sum_{i\in S_A}(y_i-\bar y_A)^2,\qquad \bar y_A=\frac{1}{|S_A|}\sum_{i\in S_A}y_i.$$

递归执行最优局部切分，直到达到停止条件。为控制复杂度，CART 可通过代价复杂度剪枝求解

$$T_{\alpha}=\arg\min_{T}\left\{R(T)+\alpha|\widetilde T|\right\},$$

其中 $T$ 为树，$R(T)$ 为训练误差，$|\widetilde T|$ 为叶节点数，$\alpha\ge0$ 控制拟合与树复杂度的折中；实际可在验证集或交叉验证中选取剪枝强度。

## 相关方法与实践

- **随机森林**：对多棵随机化树平均/投票以降低方差，见[随机森林文档](../random_forest/README.md)。
- **梯度提升树**：逐轮拟合损失的梯度残差，XGBoost 是含正则化的高效实现。
- 通过最大深度、叶节点最小样本数、最小分裂增益及剪枝控制过拟合。
- 用验证集/交叉验证评估泛化；特征重要性和分裂规则描述预测模型，不应直接解释为因果机制。

## 参考文献与 BibTeX

Quinlan, J. R. (1986). Induction of Decision Trees. *Machine Learning*, 1, 81–106. [DOI](https://doi.org/10.1007/BF00116251)；Breiman, L., Friedman, J. H., Olshen, R. A., & Stone, C. J. (1984). *Classification and Regression Trees*. [出版方页面](https://www.routledge.com/Classification-and-Regression-Trees/Breiman-Friedman-Olshen-Stone/p/book/9781315139470)

```bibtex
@article{Quinlan1986DecisionTrees,
  author  = {Quinlan, J. Ross},
  title   = {Induction of Decision Trees},
  journal = {Machine Learning},
  volume  = {1},
  pages   = {81--106},
  year    = {1986},
  doi     = {10.1007/BF00116251}
}

@book{Breiman1984CART,
  author    = {Breiman, Leo and Friedman, Jerome H. and Olshen, Richard A. and Stone, Charles J.},
  title     = {Classification and Regression Trees},
  year      = {1984},
  publisher = {Wadsworth},
  address   = {Belmont, CA},
  isbn      = {9780412048418}
}
```
