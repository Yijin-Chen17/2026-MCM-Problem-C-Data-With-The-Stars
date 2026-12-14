# 04 - 广义线性分类与正则化回归基准模型 (Generalized & Regularized Linear Baseline)

本模块补齐 `01 - 线性回归` 在**分类任务**与**强多重共线性（VIF > 10）**场景下的空白，支持单次选择运行 `'logistic'`、`'ridge'`、`'lasso'`、`'elasticnet'` 或零规则基线 `'dummy'`，输出标准预测表、系数/优势比/稀疏筛选表、正则化 CV 寻优表以及双总账。

---

## 一、 快速调用示例

```python
# 1. 逻辑回归分类基准 (自动 CV 寻优 C，输出概率与 Odds Ratio)
runner_cls = MCMGeneralizedLinearBaseline(
    train_data="data/train.csv",
    val_data="data/val.csv",
    test_data="data/test.csv",
    target_col="Risk_Label",
    id_col="sample_id",
    model_type="logistic",
    output_dir="outputs/linear_ext",   # 自动保存到 outputs/linear_ext/logistic/
).run()

# 2. Lasso / Ridge 正则化连续回归基准
runner_reg = MCMGeneralizedLinearBaseline(
    train_data="data/train.csv",
    val_data="data/val.csv",
    target_col="Score",
    model_type="lasso",                # 或 'ridge', 'elasticnet', 'dummy'
    output_dir="outputs/linear_ext",
).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `train_data` | `str / Path / DataFrame` | **必填** | 训练集 CSV 路径或 DataFrame |
| `target_col` | `str` | **必填** | 目标变量列名 |
| `val_data` / `test_data` | `str / Path / DataFrame` | `None` | 验证集 / 测试集（可选） |
| `model_type` | `str` | `'logistic'` | `'logistic'`、`'ridge'`、`'lasso'`、`'elasticnet'`、`'dummy'` |
| `task_type` | `str` | `'auto'` | 主要用于 `'dummy'` 自动区分回归或分类 |
| `output_dir` | `str / Path` | `None` | 输出根目录，写入 `<output_dir>/<run_name>/` |
| `run_name` | `str` | `None` | 子文件夹名，默认等于 `model_type` |
| `standardize` | `bool` | `True` | 仅在训练集拟合 `StandardScaler` 后应用到 val/test（正则化推荐开启） |
| `auto_tune` | `bool` | `True` | 是否通过训练集 K 折 CV 自动网格寻优 `alpha` 或 `C` |
| `alpha` / `C` | `float` | `1.0` | `auto_tune=False` 时生效的手动正则超参数 |
| `l1_ratio` | `float` | `0.5` | `elasticnet` 的 L1 比例，或 `logistic` 的 L1 混合比 (`0.0`=L2, `1.0`=L1) |
| `class_weight` | `str / dict` | `None` | `logistic` 可设为 `'balanced'` 缓解类别不平衡 |
| `target_transform` | `str` | `None` | **【特别保留】** 回归模式可选 `'log'`, `'boxcox'`, `'sqrt'`，自动逆变换还原物理量纲 |
| `compute_logit_pvalues` | `bool` | `True` | 二分类 `logistic` 时尝试补充无正则 `Logit` 的标准误与 $p$ 值参考 |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **`predictions.csv`**：`split`、`sample_index`、`[id_col]`、`y_true`、`y_pred`（回归含 `residual`；分类含各类别概率 `prob_<class>`）。
2. **`analysis/coefficients.csv`**：`class_label`、`feature`、`coef_model_scale`、`coef_orig_scale`、`abs_coef_model_scale`、`selected`（非零筛选标记）；`logistic` 额外含 `odds_ratio_model_scale` 及可选 `logit_std_err` / `logit_p_value`。
3. **`analysis/regularization_cv.csv`**（开启 `auto_tune` 且非 `dummy` 时生成）：候选超参下的 CV 均值与标准差轨迹。
4. **`run_manifest.json`** + **`run_report.md`**：双总账（目标/类别分布摘要、最佳正则参数、非零特征数、审查警告与下游指引）。
