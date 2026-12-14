# 03 - 时间序列基准模型 (Time Series Baseline)

本模块负责接收预先按时间先后划分好的 `train / val / test` 数据（CSV 路径或 `DataFrame`），每次运行单个指定时序模型（`arima` / `sarimax` / `ets` / `naive`），完成平稳性检测、定阶寻优（ARIMA/SARIMAX）、样本外预测以及内生统计产物落盘。

---

## 一、 快速调用示例

```python
for model_name in ["naive", "arima", "sarimax", "ets"]:
    runner = MCMTimeSeriesBaseline(
        train_data="data/ts_train.csv",
        val_data="data/ts_val.csv",       # 可选，时间须晚于 train
        test_data="data/ts_test.csv",     # 可选，时间须晚于 val
        target_col="Emission",
        time_col="Date",
        model_type=model_name,            # 每次选一个: 'arima', 'sarimax', 'ets', 'naive'
        output_dir="outputs/time_series", # 自动保存到 outputs/time_series/<model_name>/
        test_eval_mode="refit_train_val", # 预测 test 时合并 train+val 重拟合
        forecast_steps=12,                # 可选：额外向未来外推 12 步（0 则不外推）
        enforce_positive=False,           # 可选：非负物理量对数保护
    ).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `train_data` | `str / Path / DataFrame` | **必填** | 训练集 CSV 路径或 DataFrame |
| `target_col` | `str` | **必填** | 目标时间序列列名 |
| `val_data` | `str / Path / DataFrame` | `None` | 验证集 CSV 路径或 DataFrame（可选） |
| `test_data` | `str / Path / DataFrame` | `None` | 测试集 CSV 路径或 DataFrame（可选） |
| `time_col` | `str` | `None` | 时间戳列名；`None` 时按行序索引 |
| `freq` | `str` | `None` | 采样频率（如 `'D'`, `'W'`, `'ME'`, `'YE'`）；`None` 时自动推断 |
| `model_type` | `str` | `'arima'` | 单次选择的时序模型：`'arima'`、`'sarimax'`、`'ets'`、`'naive'`（设置 `seasonal=True` 且 `seasonal_periods>=2` 时为 Seasonal Naive，否则为 Last-Value Naive） |
| `output_dir` | `str / Path` | `None` | 输出根目录；写入 `<output_dir>/<run_name>/` |
| `run_name` | `str` | `None` | 子文件夹名称，默认等于 `model_type` |
| `order` | `tuple` | `None` | 显式指定 `(p, d, q)`；`None` 时自动网格定阶 |
| `seasonal_order` | `tuple` | `None` | 显式指定 `(P, D, Q, s)`（仅 `'sarimax'`） |
| `order_criterion` | `str` | `'bic'` | 自动定阶准则：`'bic'` 或 `'aic'` |
| `seasonal` | `bool` | `False` | 是否开启季节周期结构 |
| `seasonal_periods` | `int` | `None` | 季节周期长度（月度通常为 12，季度为 4） |
| `exog_cols` | `list[str]` | `None` | 外生协变量列名（仅 `'sarimax'` 使用） |
| `test_eval_mode` | `str` | `'refit_train_val'` | `'refit_train_val'`（用 `train+val` 重拟合预测 `test`）或 `'from_train'`（从 `train` 一次性连推 `val+test`） |
| `forecast_steps` | `int` | `0` | 额外在全部历史数据上向未知未来外推的步数（`>0` 时生成 `future_forecast.csv`） |
| `future_exog` | `str / Path / DataFrame` | `None` | 未来外推所需外生变量（`sarimax` + `exog_cols` + `forecast_steps>0` 时必填） |
| `enforce_positive` | `bool` | `False` | **【特别保留】** 非负物理量对数变换保护：仅在训练历史计算平移量并做对数拟合，点预测与 80%/95% 置信区间输出前自动逆变换还原物理量纲 |
| `auto_fix_time_gaps` | `bool` | `False` | 是否自动按日期排序并线性插补缺失时间点 |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **`predictions.csv`**：`split` (`train`/`val`/`test`)、`sample_index`、`timestamp`、`y_true`、`y_pred`、`residual`、`std_error`、`ci_80_lower`、`ci_80_upper`、`ci_95_lower`、`ci_95_upper`。
2. **`future_forecast.csv`**（仅当 `forecast_steps > 0`）：`step`、`timestamp`、`point_forecast`、`std_error`、`ci_80_lower/upper`、`ci_95_lower/upper`。
3. **`analysis/stationarity.csv`**：ADF 与 KPSS 平稳性检验统计量、$p$ 值与推荐差分阶数 $d$。
4. **`analysis/order_selection.csv`**（仅自动定阶时生成）：`(p, d, q)` 候选 AIC / BIC / LLF 排行表。
5. **`analysis/model_params.csv`**：模型估计参数、标准误与显著性。
6. **`run_manifest.json`**：结构化总账（含 `dataset_profile` 序列分布摘要、定阶结果、AIC/BIC、Ljung-Box 白噪声检验、审查报告与下游用途索引）。
7. **`run_report.md`**：自动生成的中文运行摘要报告（人类速览版）。
