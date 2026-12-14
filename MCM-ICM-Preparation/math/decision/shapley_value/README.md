# 夏普利值分析法（Shapley Value）

## 应用场景

- **合作博弈与利益/成本分摊**：在多主体协同（如供应链利润分配、碳减排责任分摊、水资源/能源联合调度、跨区域合作收益分配）中，根据各参与者的边际贡献公平分配总收益或总成本。
- **模型可解释性与特征归因（SHAP）**：将预测模型视为“合作博弈”、输入特征视为“参与者”、模型输出视为“联盟收益”，量化每个特征对单次预测（局部解释）或整体预测（全局重要性）的贡献，常用于随机森林、XGBoost 等非线性模型的归因分析。
- **多指标贡献度评估**：结合综合评价或回归模型，衡量各指标或子系统对总效用的独立与交互贡献。

## 优势与局限

- **优势**：具有严密的公理化基础，是唯一同时满足有效性、对称性、虚拟参与者和可加性四条公平公理的分配方案；既能处理参与者间的交互效应，又可直接将总效用无损分解到各个体或特征。
- **局限**：精确计算需遍历全部 $2^n$ 个子联盟，时间复杂度为 $O(2^n)$，当参与者或特征数 $n$ 较大时计算开销剧增，需依赖蒙特卡洛采样或特定结构加速（如 TreeSHAP）；当特征间存在强相关性时，标准边际采样可能生成违背现实约束的组合样本，导致归因结果产生偏差。

## 公式与 notation

### 合作博弈与 Shapley 值定义

设参与者集合为 $N=\{1,2,\ldots,n\}$，特征函数（联盟价值函数）$v: 2^N \to \mathbb{R}$ 满足 $v(\emptyset)=0$，表示子联盟 $S \subseteq N$ 合作可获得的总收益（或节约的总成本）。参与者 $i \in N$ 的 Shapley 值 $\phi_i(v)$ 定义为其在所有可能加入顺序下的期望边际贡献：

$$\phi_i(v) = \sum_{S \subseteq N \setminus \{i\}} \frac{|S|!\,(n - |S| - 1)!}{n!} \Big[v(S \cup \{i\}) - v(S)\Big].$$

其中 $|S|$ 为联盟 $S$ 的规模，$v(S \cup \{i\}) - v(S)$ 为参与者 $i$ 加入联盟 $S$ 所带来的边际贡献；组合权重 $\frac{|S|!(n-|S|-1)!}{n!}$ 表示在 $n!$ 种全排列中，恰好由集合 $S$ 排在 $i$ 之前的概率。

等价地，设 $\Pi(N)$ 为集合 $N$ 的全部 $n!$ 种排列，$P_i^\pi$ 为排列 $\pi \in \Pi(N)$ 中位于 $i$ 之前的参与者集合，则

$$\phi_i(v) = \frac{1}{n!} \sum_{\pi \in \Pi(N)} \Big[v(P_i^\pi \cup \{i\}) - v(P_i^\pi)\Big].$$

### 公平性公理（论文常用表述）

Shapley 值是唯一同时满足以下四条公理的分配向量 $\phi(v)=(\phi_1(v),\ldots,\phi_n(v))$：

1. **有效性（Efficiency）**：$\sum_{i=1}^n \phi_i(v) = v(N)$，即大联盟总收益被完全分配，不存在盈余或亏空。
2. **对称性（Symmetry）**：若对任意 $S \subseteq N \setminus \{i,j\}$ 均有 $v(S \cup \{i\}) = v(S \cup \{j\})$，则 $\phi_i(v) = \phi_j(v)$。
3. **虚拟参与者（Dummy / Null Player）**：若对任意 $S \subseteq N \setminus \{i\}$ 均有 $v(S \cup \{i\}) = v(S)$，则 $\phi_i(v) = 0$。
4. **可加性（Additivity）**：对任意两个定义在 $N$ 上的特征函数 $v$ 与 $w$，有 $\phi_i(v+w) = \phi_i(v) + \phi_i(w)$。

### 机器学习特征归因形式（SHAP）

对于预测模型 $f(\mathbf{x})$ 及待解释样本 $\mathbf{x}=(x_1,\ldots,x_n)$，将联盟价值函数定义为固定特征子集 $S$ 后的条件期望：

$$v_{\mathbf{x}}(S) = \mathbb{E}\big[f(\mathbf{X}) \mid \mathbf{X}_S = \mathbf{x}_S\big], \qquad \phi_0 = v_{\mathbf{x}}(\emptyset) = \mathbb{E}\big[f(\mathbf{X})\big].$$

据此，模型对样本 $\mathbf{x}$ 的预测值可唯一分解为基准值与各特征 Shapley 值之和：

$$f(\mathbf{x}) = \phi_0 + \sum_{i=1}^n \phi_i(v_{\mathbf{x}}).$$

## 相关方法与使用建议

- **大维度的蒙特卡洛近似**：当 $n > 15$ 时直接枚举 $2^n$ 个子集通常不可行，可基于排列等价形式随机抽取 $M$ 个排列 $\pi^{(1)},\ldots,\pi^{(M)}$，以样本均值 $\hat{\phi}_i = \frac{1}{M}\sum_{m=1}^M [v(P_i^{\pi^{(m)}}\cup\{i\}) - v(P_i^{\pi^{(m)}})]$ 近似，并检验均值收敛性与标准误。
- **树模型与黑箱模型加速**：对随机森林、XGBoost 等树集成模型，优先采用多项式复杂度的 TreeSHAP；对任意黑箱模型可用带权局部线性回归近似（KernelSHAP）。
- **共线性与群体归因**：若特征存在强共线性，独立边际采样易产生不合理组合，可改用条件采样或将高度相关特征合并为组计算 Group Shapley 值。
- **合作稳定性检验**：用于利益/成本分配时，建议补充检验特征函数是否满足超可加性（$v(S \cup T) \ge v(S) + v(T)$，$S \cap T = \emptyset$），并检查 Shapley 分配是否落在博弈的**核心（Core）**内，即是否同时满足个体理性 $\phi_i \ge v(\{i\})$ 与联盟理性 $\sum_{i \in S}\phi_i \ge v(S)$。

## 参考文献与 BibTeX

Shapley, L. S. (1953). A Value for $n$-Person Games. In H. W. Kuhn & A. W. Tucker (Eds.), *Contributions to the Theory of Games, Vol. II* (pp. 307–317). Princeton University Press. [DOI](https://doi.org/10.1515/9781400881970-018)

Lundberg, S. M., & Lee, S.-I. (2017). A Unified Approach to Interpreting Model Predictions. *Advances in Neural Information Processing Systems (NeurIPS)*, 30, 4765–4774. [arXiv](https://arxiv.org/abs/1705.07874)

```bibtex
@incollection{Shapley1953Value,
  author    = {Shapley, Lloyd S.},
  title     = {A Value for $n$-Person Games},
  booktitle = {Contributions to the Theory of Games, Vol. II},
  editor    = {Kuhn, Harold W. and Tucker, Albert W.},
  publisher = {Princeton University Press},
  pages     = {307--317},
  year      = {1953},
  doi       = {10.1515/9781400881970-018}
}

@inproceedings{Lundberg2017SHAP,
  author    = {Lundberg, Scott M. and Lee, Su-In},
  title     = {A Unified Approach to Interpreting Model Predictions},
  booktitle = {Advances in Neural Information Processing Systems},
  volume    = {30},
  pages     = {4765--4774},
  year      = {2017}
}
```
