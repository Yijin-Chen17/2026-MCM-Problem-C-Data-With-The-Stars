# 主成分分析（Principal Component Analysis, PCA）

## 应用场景

当多个数值变量相关、需要压缩维度、构造综合方向或展示数据主要变异结构时，可使用 PCA。它是无监督线性变换，不利用响应标签，也不保证保留对预测最有用的信息。

## 优势与局限

- **优势**：将相关变量转为正交主成分；按解释方差提供可量化的降维尺度；计算与复现简便。
- **局限**：最大方差不等于最大任务相关性；主成分解释可能不直观；对全局尺度和异常值敏感；线性方法难以表达流形结构。

## 推导与 notation

![pca](./image.png)

PCA（主成分分析）的本质：**把原始坐标系旋转一个角度，找到数据分布最分散（信息量最大）的新坐标轴方向，然后把数据投影上去，扔掉变化不大的方向。**

---

### 用一组具体数字走一遍 PCA 计算 5 步
假设我们有 **4 个样本**，每个样本有 **2 个特征**（比如“数学成绩”和“物理成绩”），现在想把 **2 维降成 1 维**：

$$X = \begin{pmatrix} 8 & 19 \\ 9 & 18 \\ 11 & 22 \\ 12 & 21 \end{pmatrix}$$

#### 第 1 步：去中心化（均值归零）

* **目的**：把坐标原点移到这群数据的正中心，方便后续只关注“偏离中心的程度”。
* **做法**：每一列减去该列的平均值（第 1 列均值为 `10`，第 2 列均值为 `20`）：

$$X_{\text{center}} = \begin{pmatrix} 8-10 & 19-20 \\ 9-10 & 18-20 \\ 11-10 & 22-20 \\ 12-10 & 21-20 \end{pmatrix} = \begin{pmatrix} -2 & -1 \\ -1 & -2 \\ 1 & 2 \\ 2 & 1 \end{pmatrix}$$

#### 第 2 步：计算协方差矩阵

> 一元线性回归下，决定系数 R^2 （高中学过）和协方差的关系
> 
>  $$R = \frac{Cov(X, Y)}{\sigma_x\sigma_y}$$

* **目的**：衡量两件事——**每个特征自己有多分散（方差）**，以及**两个特征之间是不是同涨同跌（协方差）**。
* **做法**：套用公式 $C = \frac{1}{m} X_{\text{center}}^T X_{\text{center}}$（其中样本数 $m = 4$）：

$$C = \frac{1}{4} \begin{pmatrix} -2 & -1 & 1 & 2 \\ -1 & -2 & 2 & 1 \end{pmatrix} \begin{pmatrix} -2 & -1 \\ -1 & -2 \\ 1 & 2 \\ 2 & 1 \end{pmatrix} = \frac{1}{4} \begin{pmatrix} 10 & 8 \\ 8 & 10 \end{pmatrix} = \begin{pmatrix} 2.5 & 2.0 \\ 2.0 & 2.5 \end{pmatrix}$$

> **看懂这个矩阵**：对角线上的 `2.5` 是两个特征各自的方差；非对角线上的 `2.0` 是协方差（正数说明一个特征变大时，另一个也跟着变大，存在高度冗余）。

#### 第 3 步：求协方差矩阵的“特征值”与“特征向量”

这是很多人卡住的地方，其实它在几何上非常直观：

* **特征向量（$u$）**：代表旋转后的**新坐标轴方向**（要求长度为 `1`）。
* **特征值（$\lambda$）**：代表所有数据投影到这个新轴上之后，**数据的离散程度（方差 / 信息量）**。

解方程 $C u = \lambda u$（具体求法通常交给程序库的线性代数模块），得到两组结果：

1. **第一主成分方向**：特征值 $\lambda_1 = 4.5$，对应的单位特征向量 $u_1 = \begin{pmatrix} 0.707 \\ 0.707 \end{pmatrix}$（即 $45^\circ$ 斜向右上方的轴）。
2. **第二主成分方向**：特征值 $\lambda_2 = 0.5$，对应的单位特征向量 $u_2 = \begin{pmatrix} -0.707 \\ 0.707 \end{pmatrix}$（与 $u_1$ 垂直的轴）。

#### 第 4 步：按特征值从大到小排序，挑选前 $k$ 个方向

* 总信息量（总方差）为 $\lambda_1 + \lambda_2 = 4.5 + 0.5 = 5.0$。
* 光是 $u_1$ 这一个方向就占了 $\frac{4.5}{5.0} = \mathbf{90\%}$ 的信息量！
* 因为我们的目标是降成 $k = 1$ 维，所以**保留 $u_1$，直接扔掉 $u_2$**。

#### 第 5 步：矩阵相乘，把旧数据投影到新轴上

* **做法**：用去中心化后的数据矩阵 $X_{\text{center}}$（$4 \times 2$），乘以选出来的特征向量 $u_1$（$2 \times 1$）：

$$Z = X_{\text{center}} \cdot u_1 = \begin{pmatrix} -2 & -1 \\ -1 & -2 \\ 1 & 2 \\ 2 & 1 \end{pmatrix} \begin{pmatrix} 0.707 \\ 0.707 \end{pmatrix} = \begin{pmatrix} -2.121 \\ -2.121 \\ 2.121 \\ 2.121 \end{pmatrix}$$

至此，原本 4 行 2 列的二维数据，成功压缩成了 4 行 1 列的一维数据 $Z$。

## 相关方法与选择

- **累计解释方差**：选择最小 $r$ 使 $\sum_{j=1}^r\lambda_j/\sum_{j=1}^p\lambda_j$ 达到预定比例；比例阈值应结合用途说明。
- **碎石图（Scree Plot）**：寻找特征值下降趋缓的位置；可结合交叉验证而非只依赖固定阈值。
- **核 PCA（Kernel PCA）**：通过核函数表达非线性结构，但解释性较弱。
- 主成分正负号可整体翻转而不改变解；比较载荷时应注意变量标准化、方向约定与样本变化。

## 参考文献与 BibTeX

Pearson, K. (1901). On Lines and Planes of Closest Fit to Systems of Points in Space. *The London, Edinburgh, and Dublin Philosophical Magazine and Journal of Science*, 2(11), 559–572. [DOI](https://doi.org/10.1080/14786440109462720)

```bibtex
@article{Pearson1901ClosestFit,
  author  = {Pearson, Karl},
  title   = {On Lines and Planes of Closest Fit to Systems of Points in Space},
  journal = {The London, Edinburgh, and Dublin Philosophical Magazine and Journal of Science},
  volume  = {2},
  number  = {11},
  pages   = {559--572},
  year    = {1901},
  doi     = {10.1080/14786440109462720}
}
```
