# ARIMA（自回归积分滑动平均模型，Autoregressive Integrated Moving Average）

## 应用场景

适用于单变量时间序列存在自相关、经有限阶差分后可近似平稳的短中期预测。非平稳趋势可能需要差分；季节周期明显时考虑 SARIMA；外部因素重要时考虑 ARIMAX/SARIMAX。

## 优势与局限

- **优势**：统计结构透明；参数可解释为滞后关系；可提供预测区间；适合作为时间序列基线。
- **局限**：线性依赖假设难表达复杂非线性或结构突变；定阶需要诊断；长跨度预测区间会扩张；差分可能损失长期关系。

## AR、I、MA 分别是什么？

ARIMA$(p,d,q)$ 的三个部分分别描述：差分后的序列如何依赖自己的过去（AR），原序列需要差分多少次（I），以及过去的随机冲击如何影响当前值（MA）。其中 $p$、$d$、$q$ 分别是这三部分的阶数。下面用 $y_t$ 表示时刻 $t$ 的观测值，$\varepsilon_t$ 表示该时刻无法由过去信息预测的随机冲击，通常假设它是零均值、方差恒定且不同时刻不相关的白噪声。

### AR：自回归（Autoregressive）

自回归用序列自身的过去值解释当前值。对平稳序列 $w_t$，AR$(p)$ 模型为

$$w_t=c+\phi_1w_{t-1}+\cdots+\phi_pw_{t-p}+\varepsilon_t.$$

$p$ 是使用的最大滞后阶数，$\phi_i$ 衡量第 $i$ 个滞后项的线性作用。例如，AR$(1)$ 为 $w_t=c+\phi_1w_{t-1}+\varepsilon_t$：上一期偏高时，这一期的预测会随 $\phi_1$ 的符号和大小调整。AR$(1)$ 在 $|\phi_1|<1$ 时具有平稳解；更高阶模型需要满足相应的平稳条件。

### I：差分（Integrated）

I 表示通过差分处理非平稳序列。一次差分计算相邻两期的变化量：

$$\Delta y_t=y_t-y_{t-1}.$$

若变化量仍不平稳，可以再次差分：

$$\Delta^2y_t=\Delta y_t-\Delta y_{t-1}=y_t-2y_{t-1}+y_{t-2}.$$

$d$ 是差分次数：$d=0$ 表示直接建模原序列，$d=1$ 表示建模一期变化量，$d=2$ 表示建模变化量的变化。这里所说的平稳通常指均值、方差和自协方差结构不随时间改变。差分并非处理所有趋势的唯一方法，也不宜过度差分；预测差分序列后，需要逐步还原到原序列尺度。

### MA：移动平均（Moving Average）

移动平均用过去的随机冲击解释当前值。对平稳序列 $w_t$，MA$(q)$ 模型为

$$w_t=c+\varepsilon_t+\theta_1\varepsilon_{t-1}+\cdots+\theta_q\varepsilon_{t-q}.$$

$q$ 是冲击影响的最大滞后阶数，$\theta_j$ 衡量第 $j$ 期之前的冲击对当前值的作用。例如，MA$(1)$ 为 $w_t=c+\varepsilon_t+\theta_1\varepsilon_{t-1}$：上期未预料到的冲击还会影响本期。这里的 MA 是对**随机冲击**的线性组合，不是对最近几个观测值取平均的移动平均平滑法；冲击不可直接观测，通常通过模型估计。

## 将三个部分组合起来

对观测序列 $y_t$，差分算子 $\Delta=1-B$，其中滞后算子 $By_t=y_{t-1}$。若对序列做 $d$ 阶差分后满足平稳性假设，ARIMA$(p,d,q)$ 写为

$$\phi(B)(1-B)^d y_t=c+\theta(B)\varepsilon_t,$$

其中

$$\phi(B)=1-\phi_1B-\cdots-\phi_pB^p,\qquad \theta(B)=1+\theta_1B+\cdots+\theta_qB^q.$$

$\phi_i,\theta_j$ 为待估参数，$c$ 为差分后方程中的常数项。令 $w_t=(1-B)^dy_t$，等价形式为

$$w_t=c+\sum_{i=1}^{p}\phi_iw_{t-i}+\varepsilon_t+\sum_{j=1}^{q}\theta_j\varepsilon_{t-j}.$$

例如，ARIMA$(1,1,1)$ 先做一次差分，再对变化量使用一个 AR 项和一个 MA 项：

$$\Delta y_t=c+\phi_1\Delta y_{t-1}+\varepsilon_t+\theta_1\varepsilon_{t-1}.$$

也就是说，本期变化由上期变化、上期冲击和本期新冲击共同描述。若 $p=q=0$、$d=1$，则 $y_t=y_{t-1}+c+\varepsilon_t$，即带漂移的随机游走。是否包含常数项取决于模型设定；当 $d>0$ 时，它会影响原序列的长期趋势。

## 建模步骤

1. **观察序列并确定差分阶数 $d$**：查看趋势、季节性和方差变化，结合领域知识及平稳性检验判断是否需要差分。
2. **选择 $p$ 和 $q$**：查看差分后序列的自相关函数（ACF）和偏自相关函数（PACF），初步提出候选模型；实际数据中的图形不一定呈现理想截尾或拖尾。
3. **估计并比较模型**：拟合候选模型，检查参数及平稳性、可逆性条件，并结合信息准则比较。对数似然为 $\ell$、估计参数数目为 $k$、样本量为 $n$ 时，$AIC=-2\ell+2k$，$BIC=-2\ell+k\ln n$；在可比较的候选模型中，较小值体现拟合与复杂度的折中。
4. **诊断和验证**：检查残差是否仍有自相关，再用按时间顺序划分的数据做滚动预测，比较样本外误差与预测区间。

## 相关方法与诊断

- **SARIMA**：加入季节阶数 $(P,D,Q)_s$ 表达周期 $s$ 的季节自相关。
- **残差白噪声检验**：检查残差 ACF 与 Ljung–Box 检验；残差仍有结构说明模型未充分捕捉依赖。
- **样本外回测**：滚动起点或扩展窗口验证，报告 MAE/RMSE，并与朴素预测（如上一期值/季节朴素值）比较。
- 差分阶数应尽量简洁；若存在断点、异常干预或时变方差，需显式处理，不能依赖自动定阶替代领域判断。

## 参考文献与 BibTeX

Box, G. E. P., & Jenkins, G. M. (1970). *Time Series Analysis: Forecasting and Control*. Holden-Day. [WorldCat 书目记录](https://search.worldcat.org/title/107533)

```bibtex
@book{BoxJenkins1970TimeSeries,
  author    = {Box, George E. P. and Jenkins, Gwilym M.},
  title     = {Time Series Analysis: Forecasting and Control},
  year      = {1970},
  publisher = {Holden-Day},
  address   = {San Francisco}
}
```
