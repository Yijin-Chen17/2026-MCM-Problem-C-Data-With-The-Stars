# 03 - 时间序列基准学术指南与产物解读手册 (GUIDE)

> 本文档专为数学建模竞赛（MCM/ICM）的**建模手（Modeler）**与**论文手（Writer）**编写。旨在系统阐述时间序列统计模型的数理基础、平稳性与白噪声检验判别准则、AIC/BIC 定阶机制及产出文件解读方式，并提供可直接贴入 Overleaf 论文的 LaTeX 公式块与英文学术写作模板。

---

## 一、 时间序列统计模型在数学建模中的本质与战略定位

### 1.1 它在数学上完成了什么？
不同于截面数据模型（假设样本独立同分布 $i.i.d.$），时间序列模型建立在**时间因果自相关性（Temporal Serial Correlation）**之上。依据经典 **Wold 分解定理（Wold Decomposition Theorem）**，任何协方差平稳的时间序列 $y_t$ 均可被唯一分解为两个互不相关的正交部分：

$$y_t = \mu + \sum_{j=0}^\infty \psi_j \varepsilon_{t-j} + \eta_t$$

* $\sum_{j=0}^\infty \psi_j \varepsilon_{t-j}$：由历史随机白噪声冲击驱动的纯线性不规则过程（满足 $\sum \psi_j^2 < \infty$）；
* $\eta_t$：完全确定性分量（如常数均值、确定性多项式趋势或正弦周期波动）。

时间序列基准（ARIMA / SARIMAX / Holt-Winters）通过建立差分方程，从历史自相关结构中提炼确定性信息，将未被解释的误差逼近为标准高斯白噪声 $\varepsilon_t \sim \mathcal{N}(0, \sigma^2)$。

### 1.2 为什么必须在赛题中建立时间序列基准（Baseline）？
1. **防止“伪回归（Spurious Regression）”与虚假高拟合**：非平稳序列由于具有相同时间漂移趋势，直接做普通回归往往会呈现假象高 $R^2$。ARIMA 强制检查平稳性与差分阶数，确保因果推导严谨。
2. **量化外推不确定性（Confidence Fan Band）**：随着预测步长 $h$ 增加，外推预测误差方差理论上呈发散趋势（$\operatorname{Var}(e_{t+h}) = \sigma^2 \sum_{j=0}^{h-1} \psi_j^2$）。模型直接产出 $80\%$ 与 $95\%$ 置信带，为下游绘图和风险分析提供严谨支撑。
3. **为深度学习/前沿算法提供基准底线**：在相同时间因果划分下，量化后续进阶模型（如 LSTM、Informer、Prophet）相比经典时序基准的性能增益。

---

## 二、 数理模型机理与可选参数 (`model_type` & 特殊配置)

本脚本每次运行单个选定模型，结果自动保存至 `<output_dir>/<model_type>/`：

### 2.1 ARIMA $(p, d, q)$ 模型 (`model_type='arima'`)
设滞后算子为 $B$（$B^k y_t = y_{t-k}$），$d$ 阶差分算子为 $\nabla^d = (1 - B)^d$：

$$\Phi_p(B)(1 - B)^d y_t = c + \Theta_q(B)\varepsilon_t$$

其中 $\Phi_p(B) = 1 - \sum_{i=1}^p \phi_i B^i$ 为自回归多项式，$\Theta_q(B) = 1 + \sum_{j=1}^q \theta_j B^j$ 为移动平均多项式，$\varepsilon_t \stackrel{i.i.d.}{\sim} \mathcal{N}(0, \sigma^2)$。

### 2.2 SARIMAX 带季节与外生变量拓展 (`model_type='sarimax'`)
当序列受外部协变量 $\mathbf{x}_t$（`exog_cols`）驱动或具备周期为 $s$（`seasonal_periods`）的季节波动时：

$$\Phi_p(B)\tilde{\Phi}_P(B^s)(1 - B)^d (1 - B^s)^D \left( y_t - \boldsymbol{\beta}^\top \mathbf{x}_t \right) = \Theta_q(B)\tilde{\Theta}_Q(B^s)\varepsilon_t$$

### 2.3 Holt-Winters 指数平滑 (`model_type='ets'`)
对于样本量较小（$N < 50$）且趋势/季节规律稳定的序列，通过三组平滑参数 $(\alpha, \beta, \gamma \in [0, 1])$ 递推更新：

$$\begin{aligned}
\text{水平方程 (Level):} \quad & \ell_t = \alpha (y_t - s_{t-m}) + (1 - \alpha)(\ell_{t-1} + b_{t-1}) \\
\text{趋势方程 (Trend):} \quad & b_t = \beta (\ell_t - \ell_{t-1}) + (1 - \beta)b_{t-1} \\
\text{季节方程 (Seasonal):} \quad & s_t = \gamma (y_t - \ell_t) + (1 - \gamma)s_{t-m} \\
\text{未来预测 (Forecast):} \quad & \hat{y}_{t+h} = \ell_t + h b_t + s_{t-m + (h \bmod m)}
\end{aligned}$$

### 2.4 特别保留的工程选项说明
* **`enforce_positive=True`（物理非负对数保护）**：针对人口、碳排、价格等不能为负的物理量，仅在各自拟合历史段计算安全平移量 $c$ 并取 $\ln(y + c)$ 拟合建模，在输出 `predictions.csv` 与 `future_forecast.csv` 的点预测和 80%/95% 置信区间时自动执行 $\exp(\cdot) - c$ 精确逆变换还原物理量纲。
* **`test_eval_mode`（验证与测试衔接方式）**：
  * `'refit_train_val'`（默认）：先用 `train` 拟合预测 `val`；预测 `test` 时合并 `train+val` 重拟合，保证预测紧邻真实最新历史，避免跨过 `val` 长距离盲推导致失真。
  * `'from_train'`：仅用 `train` 拟合后一次性连续外推覆盖 `val` 与 `test`（适合专门测试长程外推衰减）。
* **`forecast_steps`**：设为 `0` 时仅在 `train / val / test` 上做回测输出 `predictions.csv`；设为 $>0$ 时额外在全部历史数据上重拟合，向未来外推 $h$ 步并写入 `future_forecast.csv`。

---

## 三、 统计假设检验准则与产出文件映射

| 检验 / 产物 | 对应输出位置 | 检验原假设 $H_0$ / 指标 | 临界判断阈值与含义 |
| :--- | :--- | :--- | :--- |
| **ADF 单位根检验** | `analysis/stationarity.csv` | $H_0$: 序列存在单位根（非平稳） | $p < 0.05$ 拒绝原假设，确认为平稳；否则需进行差分 ($d \ge 1$)。 |
| **KPSS 平稳性检验** | `analysis/stationarity.csv` | $H_0$: 序列是平稳的 | $p > 0.05$ 无法拒绝原假设，支持平稳结论，与 ADF 交叉互验定阶 `recommended_d`。 |
| **AIC / BIC 网格寻优** | `analysis/order_selection.csv` | $\text{BIC} = k\ln(n) - 2\ln(\hat{L})$ | 值越小越好；美赛默认首选 BIC（对复杂参数惩罚更重，防过拟合）。 |
| **参数显著性检验** | `analysis/model_params.csv` | $H_0$: 模型系数 $= 0$ | 查看 `coef`、`std_err`、`z_stat`、`p_value`，检查 AR/MA/外生项是否显著。 |
| **残差白噪声检验** | `run_manifest.json` (`intrinsic_diagnostics.ljung_box_pvalue`) | $H_0$: 残差不含自相关（纯白噪声） | **$p > 0.05$ 合格**（`residuals_white_noise=True`），证明有效时序信号已提取充分。 |
| **回测与未来区间** | `predictions.csv` / `future_forecast.csv` | `sample_index`, `y_true`, `y_pred`, `ci_80_*`, `ci_95_*` | 交给下游评估算 RMSE/MAE/MAPE/$R^2$/MDA，并绘制置信扇形图（另同步生成人类速览 `run_report.md`）。 |

---

## 四、 论文写作模板（Overleaf LaTeX 与学术英文）

### 4.1 数理模型描述段落 (Model Formulation)
可直接替换变量符号后贴入论文第 3 节：

```latex
\subsection{Time Series Baseline Model Formulation: ARIMA}
To capture temporal dependence and dynamic momentum without succumbing to spurious correlation, we establish an Autoregressive Integrated Moving Average (ARIMA) baseline. Let $\{y_t\}_{t=1}^T$ denote the observation sequence. The general $\text{ARIMA}(p, d, q)$ framework is mathematically formulated using the backshift operator $B$ as:

\begin{equation}
    \left(1 - \sum_{i=1}^p \phi_i B^i\right) (1 - B)^d y_t = c + \left(1 + \sum_{j=1}^q \theta_j B^j\right) \varepsilon_t
\end{equation}

where $d \in \{0, 1, 2\}$ represents the integration order guaranteeing covariance stationarity, $\phi_i$ are the autoregressive coefficients characterizing persistence, and $\theta_j$ capture the moving average shocks. The disturbance terms satisfy white noise assumptions $\varepsilon_t \stackrel{i.i.d.}{\sim} \mathcal{N}(0, \sigma^2)$. The optimal lag structure $(p^*, d^*, q^*)$ is rigorously identified by minimizing the Bayesian Information Criterion (BIC):

\begin{equation}
    \text{BIC}(p, q) = (p + q + 1)\ln(T) - 2\ln \mathcal{L}(\hat{\boldsymbol{\phi}}, \hat{\boldsymbol{\theta}}, \hat{\sigma}^2)
\end{equation}
```

### 4.2 平稳性检验与白噪声诊断讨论段落（基于 `analysis/stationarity.csv` 与 `run_manifest.json`）

> "As summarized by the stationarity diagnostics, the Augmented Dickey-Fuller (ADF) and Kwiatkowski-Phillips-Schmidt-Shin (KPSS) tests jointly determine the optimal differencing order $d$ to guarantee covariance stationarity. After selecting the optimal lag specification via BIC minimization, the Ljung-Box portmanteau test on the training residuals yields $p > 0.05$, confirming that the residuals behave as white noise and that the model has adequately extracted the systematic temporal dynamics."

### 4.3 样本外预测与政策敏感性讨论段落（基于 `predictions.csv` 下游评估与 `future_forecast.csv`）

> "We conduct a strictly causal out-of-sample evaluation on the reserved chronological validation and test segments. As reflected by the prediction intervals in the $h$-step forecast horizon, the $95\%$ confidence band progressively widens as the forecast horizon increases, illustrating the theoretical divergence of cumulative shock uncertainty. This structural uncertainty dictates that policy interventions should be enacted proactively within the near-term window before systemic volatility escalates."
