# XGBoost（Extreme Gradient Boosting）

## 应用场景

XGBoost 是正则化梯度提升树实现，适用于结构化表格数据的回归、分类和排序。逐轮加入树来拟合当前损失的负梯度，适合需要高预测性能并可接受一定调参工作的任务。

## 优势与局限

- **优势**：支持非线性与高阶交互；包含树复杂度正则化；可处理缺失分支与稀疏特征；支持并行化树构建。
- **局限**：超参数较多，过拟合风险仍需验证；整体解释性低于简单模型；对小样本任务不一定优于线性或统计基线；重要性不能解释因果。

## 加法模型与二阶近似（含 notation）

对于 $n$ 个观测，令第 $i$ 个样本预测为 $\hat y_i$，损失函数为 $l(y_i,\hat y_i)$。第 $t$ 轮新增树 $f_t\in\mathcal{F}$，预测更新为 $\hat y_i^{(t)}=\hat y_i^{(t-1)}+f_t(\mathbf{x}_i)$。目标函数为

$$\mathcal{L}^{(t)}=\sum_{i=1}^{n}l(y_i,\hat y_i^{(t-1)}+f_t(\mathbf{x}_i))+\Omega(f_t)+\text{constant},$$

常用树复杂度惩罚为

$$\Omega(f)=\gamma T+\frac{\lambda}{2}\sum_{j=1}^{T}w_j^2,$$

其中 $T$ 为叶节点数，$w_j$ 为叶节点权重，$\gamma$ 惩罚增加叶子，$\lambda$ 惩罚叶权重幅度。对损失在当前预测处作二阶 Taylor 展开，记 $g_i=\partial_{\hat y}l(y_i,\hat y_i^{(t-1)})$、$h_i=\partial^2_{\hat y}l(y_i,\hat y_i^{(t-1)})$，则本轮近似目标为

$$\widetilde{\mathcal{L}}^{(t)}=\sum_{i=1}^{n}\left[g_i f_t(\mathbf{x}_i)+\frac{1}{2}h_i f_t^2(\mathbf{x}_i)\right]+\Omega(f_t).$$

若样本 $i$ 落入叶节点 $j$，令 $I_j$ 为该叶样本集合，$G_j=\sum_{i\in I_j}g_i$、$H_j=\sum_{i\in I_j}h_i$。固定树结构时，最优叶权重和对应目标为

$$w_j^*=-\frac{G_j}{H_j+\lambda},\qquad \widetilde{\mathcal{L}}^*=-\frac{1}{2}\sum_{j=1}^{T}\frac{G_j^2}{H_j+\lambda}+\gamma T.$$

树分裂通过比较分裂前后的目标下降量选择；$\gamma$ 控制是否增加叶子，$\lambda$ 控制叶值收缩。该推导采用二阶局部近似，因此逐轮贪心建树并不保证整个非凸加法模型的全局最优。

## 相关方法与调参

- **梯度提升树（GBDT）**：通用逐步加法模型；XGBoost 的重点改进包含二阶目标、正则项和稀疏/分布式计算优化。
- 重点控制树深度、学习率、树数、行/列采样率、$\gamma$、$\lambda$ 和 $L_1$ 惩罚；较低学习率通常需要更多树。
- 使用早停并仅在验证集上决定停止轮数；时序问题用时间顺序验证，不应随机打乱。
- 通过 SHAP 或置换重要性解释模型输出，同时报告其解释是模型关联而非因果结论。

## 与随机森林的对比与选型

| 比较维度 | XGBoost | 随机森林（Random Forest） | 选型建议 |
|---|---|---|---|
| 集成方式 | Boosting：逐轮拟合损失梯度，后续树修正已有模型 | Bagging：独立训练多棵随机化树后平均/投票 | 可把随机森林当稳健基准，再判断 Boosting 是否带来稳定的样本外收益 |
| 预测表现 | 有合适调参和验证时常能拟合复杂表格关系；对设置较敏感 | 通常提供较强、较稳的非线性基线 | 不能预设谁更准；用相同训练/验证切分或交叉验证比较 RMSE、MAE、AUC 等任务指标 |
| 过拟合控制 | 需共同调节树深、学习率、轮数、采样率和正则项，常用早停 | 可通过树深、叶节点样本数和特征子采样控制，默认配置通常较易启动 | 验证样本有限或快速建模时先选随机森林；验证数据充足且能调参时再优化 XGBoost |
| 缺失与稀疏数据 | 实现包含稀疏感知分裂与缺失默认方向 | 对缺失值的支持取决于具体软件实现，常需预处理 | 以实现文档和实际数据流水线为准，确保比较时预处理一致且无数据泄漏 |
| 训练结构 | 轮次顺序训练，分裂搜索可高效并行 | 树之间可并行训练 | 大规模任务需基于实际硬件和数据基准测试运行时间、内存和模型体积 |
| 解释与外推 | 非线性树集成，可用 SHAP；不擅长训练范围外的趋势外推 | 同样可解释到特征贡献层面，但不提供机制性因果解释；外推弱 | 需要机制解释或范围外预测时，结合线性/时间序列模型和领域模型作为对照 |

**为什么选择 XGBoost**：当主要目标是提高结构化数据的预测质量，且有足够验证数据来调整学习率、树复杂度和早停轮数时，XGBoost 提供了带正则化的逐步提升框架。它应通过验证结果证明优于随机森林，而不是仅凭算法复杂度入选。

**何时选择随机森林**：需要快速、稳定、调参较少的树模型基线，数据量或验证集不足以支撑细致调参，或 XGBoost 的提升小于其额外训练和维护成本时，随机森林往往更合适。两者都应与线性模型和领域基准共同评估。

## 参考文献与 BibTeX

Chen, T., & Guestrin, C. (2016). XGBoost: A Scalable Tree Boosting System. In *Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining*, 785–794. [DOI](https://doi.org/10.1145/2939672.2939785)

```bibtex
@inproceedings{ChenGuestrin2016XGBoost,
  author    = {Chen, Tianqi and Guestrin, Carlos},
  title     = {XGBoost: A Scalable Tree Boosting System},
  booktitle = {Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining},
  pages     = {785--794},
  year      = {2016},
  doi       = {10.1145/2939672.2939785}
}
```
