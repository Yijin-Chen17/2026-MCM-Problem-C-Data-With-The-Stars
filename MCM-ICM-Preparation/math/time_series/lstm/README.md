# 长短期记忆网络（Long Short-Term Memory, LSTM）

## 应用场景

LSTM 是循环神经网络的一种，适用于序列中存在非线性动态和较长时间依赖的分类、预测或序列标注任务。它需要按时间顺序构造输入窗口；样本量较小或序列机制近似线性时，应先和 ARIMA、ETS、线性回归等基线比较。

## 优势与局限

- **优势**：门控结构能够选择保留或遗忘历史信息；可学习非线性序列关系；适用于多变量序列。
- **局限**：参数较多且训练成本较高；对样本量、归一化、窗口长度和超参数敏感；可解释性弱；不能自动消除数据泄漏或趋势漂移。

## 门控递推公式与 notation

![LSTM](image.png)

在时间步 $t$，输入为 $\mathbf{x}_t$，上一隐藏状态和记忆状态分别为 $\mathbf{h}_{t-1}$、$\mathbf{c}_{t-1}$。LSTM 通过遗忘门、输入门和输出门更新状态：

$$\begin{aligned}
\mathbf{f}_t&=\sigma(W_f\mathbf{x}_t+U_f\mathbf{h}_{t-1}+\mathbf{b}_f),\\
\mathbf{i}_t&=\sigma(W_i\mathbf{x}_t+U_i\mathbf{h}_{t-1}+\mathbf{b}_i),\\
\widetilde{\mathbf{c}}_t&=\tanh(W_c\mathbf{x}_t+U_c\mathbf{h}_{t-1}+\mathbf{b}_c),\\
\mathbf{c}_t&=\mathbf{f}_t\odot\mathbf{c}_{t-1}+\mathbf{i}_t\odot\widetilde{\mathbf{c}}_t,\\
\mathbf{o}_t&=\sigma(W_o\mathbf{x}_t+U_o\mathbf{h}_{t-1}+\mathbf{b}_o),\\
\mathbf{h}_t&=\mathbf{o}_t\odot\tanh(\mathbf{c}_t).
\end{aligned}$$

其中 $W_*$、$U_*$ 为权重矩阵，$\mathbf{b}_*$ 为偏置，$\sigma(z)=1/(1+e^{-z})$，$\odot$ 表示逐元素乘法。遗忘门控制旧记忆保留比例，输入门控制候选信息写入程度，输出门控制记忆状态对隐藏表示的贡献。预测头可将 $\mathbf{h}_t$ 映射为分类概率或连续响应；参数通常通过反向传播穿越时间（Backpropagation Through Time）最小化任务损失并加权重衰减。

## 相关方法与实践

- **GRU（Gated Recurrent Unit）**：门控结构较简洁，参数通常少于同规模 LSTM，可作为替代对照。
- **滑动窗口与滚动预测**：仅用预测时点之前可获得的信息构造输入；标准化器只在训练数据拟合。
- 采用早停、dropout 或权重衰减控制过拟合；报告窗口长度、隐藏单元、层数、随机种子及验证方式。
- 多步预测要说明递归式预测还是直接多输出预测；按时间划分训练、验证和测试集，禁止随机打乱。

## 参考文献与 BibTeX

Hochreiter, S., & Schmidhuber, J. (1997). Long Short-Term Memory. *Neural Computation*, 9(8), 1735–1780. [DOI](https://doi.org/10.1162/neco.1997.9.8.1735)

```bibtex
@article{HochreiterSchmidhuber1997LSTM,
  author  = {Hochreiter, Sepp and Schmidhuber, J{"u}rgen},
  title   = {Long Short-Term Memory},
  journal = {Neural Computation},
  volume  = {9},
  number  = {8},
  pages   = {1735--1780},
  year    = {1997},
  doi     = {10.1162/neco.1997.9.8.1735}
}
```
