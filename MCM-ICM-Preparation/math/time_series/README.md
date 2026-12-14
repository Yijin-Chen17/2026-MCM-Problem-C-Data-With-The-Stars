# 时间序列与预测 / Time Series and Forecasting

## 本板块解决什么问题

对按时间顺序观测的数据建模，利用趋势、季节性、自相关或外生变量预测未来。时间序列验证必须保持时间顺序，不能随机打乱训练集和测试集。

## 方法索引

| 方法 | 主要用途 | 链接 |
|---|---|---|
| ARIMA | 非季节性单变量序列的自回归与移动平均建模 | [README](arima/README.md) |
| 长短期记忆网络（Long Short-Term Memory, LSTM） | 非线性序列关系和较长期依赖建模 | [README](lstm/README.md) |

## 进一步扩展

SARIMA 加入季节差分/季节项；SARIMAX 加入外生变量；ETS/Holt–Winters 适合以平滑方式表达趋势和季节性。LSTM 可建模非线性与较长序列依赖，但需要更多数据和调参。模型比较应结合滚动起点样本外误差、残差诊断和复杂度控制。
