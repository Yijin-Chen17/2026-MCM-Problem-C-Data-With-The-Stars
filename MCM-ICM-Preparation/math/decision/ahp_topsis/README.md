# 层次分析法与 TOPSIS（Analytic Hierarchy Process & TOPSIS）

## 应用场景

AHP 适合将目标分解为准则层次，并用成对比较表达专家相对偏好；TOPSIS 在给定指标方向与权重后，按方案到正理想解和负理想解的相对距离排序。二者可组合为“AHP 权重 + TOPSIS 排序”。

## 优势与局限

- **优势**：层次结构容易沟通；AHP 可显式检查判断一致性；TOPSIS 同时考虑靠近理想解与远离负理想解。
- **局限**：（主观赋权重？？？）AHP 判断数量随准则数平方增长，主观判断可能不一致；TOPSIS 排名依赖归一化、指标方向与权重，加入/删除方案可能改变排名。

## 公式与 notation

### AHP 权重

![alt text](image.png)

对 $q$ 个准则构造正互反判断矩阵 $A=(a_{ij})$，其中 $a_{ij}$ 表示准则 $i$ 相对准则 $j$ 的重要程度，满足 $a_{ii}=1$、$a_{ji}=1/a_{ij}$。权重向量 $\mathbf{w}$ 可由主特征向量获得：

$$A\mathbf{w}=\lambda_{\max}\mathbf{w},\qquad w_j\ge0,\quad \sum_{j=1}^q w_j=1.$$

一致性指标和一致性比率通常定义为

$$CI=\frac{\lambda_{\max}-q}{q-1},\qquad CR=\frac{CI}{RI_q},$$

其中 $RI_q$ 为随机一致性指标。$CR$ 较高表示成对判断偏离完全一致较多，应复核判断；常见阈值仅为经验规则，应注明所用标准及矩阵规模。

### TOPSIS 排序

设 $m$ 个备选方案、$q$ 个准则的原始矩阵为 $X=(x_{ij})$。向量归一化得到 $r_{ij}=x_{ij}/\sqrt{\sum_{i=1}^{m}x_{ij}^2}$，加权矩阵为 $v_{ij}=w_jr_{ij}$。经效益型/成本型方向处理后，正、负理想点分别记为 $A^+=(v_1^+,\ldots,v_q^+)$ 与 $A^-=(v_1^-,\ldots,v_q^-)$。方案 $i$ 的欧氏距离与贴近度为

$$D_i^+=\sqrt{\sum_{j=1}^qw_j(r_{ij}-r_j^+)^2},\quad D_i^-=\sqrt{\sum_{j=1}^qw_j(r_{ij}-r_j^-)^2},\quad C_i=\frac{D_i^-}{D_i^++D_i^-}.$$

其中 $w_j$ 是准则权重，$C_i\in[0,1]$ 越大表示方案更接近正理想点且更远离负理想点。若采用上文已加权的 $v_{ij}$ 计算距离，距离式中不应再次乘权重；本文统一采用未加权归一化值 $r_{ij}$ 并在距离中按 $w_j$ 加权。

## 相关方法与使用建议

- 可用熵权或专家权重替代 AHP 权重，也可混合主客观权重；需报告权重生成规则。
- 对权重、正向化方法和归一化方法做扰动，统计排名变化或 Kendall 秩相关。
- 先明确成本型、效益型及目标区间型指标的变换；异常极值会显著改变 TOPSIS 归一化尺度。
- AHP 的成对比较尺度应说明来源；准则太多时可分层、合并近似重复指标。

## 参考文献与 BibTeX

Saaty, T. L. (1986). Axiomatic Foundation of the Analytic Hierarchy Process. *Management Science*, 32(7), 841–855. [DOI](https://doi.org/10.1287/mnsc.32.7.841)

```bibtex
@article{Saaty1986AHP,
  author  = {Saaty, Thomas L.},
  title   = {Axiomatic Foundation of the Analytic Hierarchy Process},
  journal = {Management Science},
  volume  = {32},
  number  = {7},
  pages   = {841--855},
  year    = {1986},
  doi     = {10.1287/mnsc.32.7.841}
}
```
