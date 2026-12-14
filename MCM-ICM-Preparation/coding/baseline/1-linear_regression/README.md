# 01 - 线性回归基准模型 (Linear Regression Baseline)

本模块负责接收预先划分并预处理好的 `train / val / test` 数据（CSV 路径或 `DataFrame`），完成线性回归拟合、预测输出与模型内生统计产物落盘（不包含绘图、LaTeX 与通用评估）。

---

## 一、 快速调用示例

```python
from coding.baseline.1-linear_regression import ...  # 或直接运行本脚本配置区
# 若直接按模块路径运行：python coding/baseline/1-linear_regression/1-linear_regression.py

runner = MCMRegressionBaseline(
    train_data="data/train.csv",
    val_data="data/val.csv",          # 可选
    test_data="data/test.csv",        # 可选
    target_col="Medal_Score",
    id_col="sample_id",               # 可选，训练时剔除，预测表原样带回
    model_type="ols",                 # 可选: "ols", "rlm"
    output_dir="outputs/regression",  # 将自动保存到 outputs/regression/ols/
    target_transform=None,            # 可选: None, "log", "boxcox", "sqrt"
    feature_scaling=None,             # 可选: None, "zscore", "minmax", "robust", "centering"
).run()

# 对全新未见 CSV/DataFrame 推理预测
new_preds = runner.predict("data/unseen.csv")
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `train_data` | `str / Path / DataFrame` | **必填** | 训练集 CSV 路径或 DataFrame |
| `target_col` | `str` | **必填** | 目标变量列名 |
| `val_data` | `str / Path / DataFrame` | `None` | 验证集 CSV 路径或 DataFrame（可选） |
| `test_data` | `str / Path / DataFrame` | `None` | 测试集 CSV 路径或 DataFrame（可选） |
| `feature_cols` | `list[str]` | `None` | 特征列列表；`None` 时自动使用除 `target_col` 与排除列外的全部列 |
| `id_col` | `str` | `None` | 样本 ID 列；训练时自动剔除，输出 `predictions.csv` 时带回 |
| `exclude_cols` | `list[str]` | `None` | 额外要剔除的列名 |
| `model_type` | `str` | `'ols'` | 单次选择的模型：`'ols'`（普通最小二乘）或 `'rlm'`（Huber 稳健回归） |
| `output_dir` | `str / Path` | `None` | 输出根目录；调用 `.run()` 或 `.save()` 时写入 `<output_dir>/<run_name>/` |
| `run_name` | `str` | `None` | 输出子目录名，默认等于 `model_type` |
| `feature_scaling` | `str` | `None` | 可选无泄露缩放：`None`, `'zscore'`, `'minmax'`, `'robust'`, `'centering'` |
| `target_transform` | `str` | `None` | **【特别保留】** 可选目标变换：`None`, `'log'`, `'boxcox'`, `'sqrt'`。仅在训练集拟合平移量 `shift` 与 `lambda`，预测后自动精确逆变换还原 `y_pred` 与 `ci/pi` 到原始物理量纲 |
| `log_features` | `list[str]` | `None` | 可选指定取对数的特征列名 |
| `add_polynomial` | `bool` | `False` | 是否引入中心化二次项 |
| `add_interactions` | `bool` | `False` | 是否引入中心化两两交互项 |
| `drop_constant_features` | `bool` | `True` | 审查检测到零方差常量列时是否自动剔除 |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **`predictions.csv`**：包含 `split` (`train`/`val`/`test`)、`sample_index`、`[id_col]`、`y_true`、`y_pred`、`residual`（若 `ols` 额外含 `ci_lower/ci_upper/pi_lower/pi_upper`；若开启目标变换额外含 `y_true_transformed/y_pred_transformed`）。
2. **`analysis/coefficients.csv`**：`feature`、`coef`、`std_err`、`t_stat`、`p_value`、`significance`（`***`/`**`/`*`）、`ci_lower`、`ci_upper`、`std_beta`、`abs_std_beta`。
3. **`analysis/vif.csv`**：`feature`、`vif`。
4. **`run_manifest.json`**：结构化总账（含 `dataset_profile` 目标分布摘要、`model_config`、LINE 统计检验 `intrinsic_diagnostics`、审查报告 `audit_report` 与 `downstream_usage_guide`）。
5. **`run_report.md`**：自动生成的中文运行摘要报告（人类速览版）。
