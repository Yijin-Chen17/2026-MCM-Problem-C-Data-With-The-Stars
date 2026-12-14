# 02 - 树模型基准模型 (Tree-based Models Baseline)

本模块负责接收预先划分并预处理好的 `train / val / test` 数据（CSV 路径或 `DataFrame`），每次运行单个指定树模型（内置零额外依赖 `rf` / `dt` / `et` / `gbr` / `hgb`，以及可选 `xgb` / `lgbm`），并将预测表与模型内生分析数据按模型名称自动分目录落盘。

---

## 一、 快速调用示例

```python
# 切换 model_type 即可把不同模型的结果自动存进 outputs/tree_models/<model_type>/
for model_name in ["dt", "rf", "et", "gbr", "hgb"]:
    runner = MCMTreeBaseline(
        train_data="data/train.csv",
        val_data="data/val.csv",          # 可选
        test_data="data/test.csv",        # 可选
        target_col="Target",
        id_col="sample_id",               # 可选
        task_type="auto",                 # 'auto', 'regression', 'classification'
        model_type=model_name,            # 内置: 'rf', 'dt', 'et', 'gbr', 'hgb'; 可选: 'xgb', 'lgbm'
        output_dir="outputs/tree_models",
    ).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `train_data` | `str / Path / DataFrame` | **必填** | 训练集 CSV 路径或 DataFrame |
| `target_col` | `str` | **必填** | 目标变量列名 |
| `val_data` | `str / Path / DataFrame` | `None` | 验证集 CSV 路径或 DataFrame（可选；存在时置换重要性优先在 `val` 上计算） |
| `test_data` | `str / Path / DataFrame` | `None` | 测试集 CSV 路径或 DataFrame（可选） |
| `feature_cols` | `list[str]` | `None` | 特征列列表；`None` 时自动选取除 `target_col` 与排除列外的全部列 |
| `id_col` | `str` | `None` | 样本 ID 列；训练时剔除，保存 `predictions.csv` 时带回 |
| `exclude_cols` | `list[str]` | `None` | 额外排除的列名列表 |
| `task_type` | `str` | `'auto'` | `'auto'`、`'regression'` 或 `'classification'` |
| `model_type` | `str` | `'rf'` | 单次选择的树模型：内置 `'rf'`、`'dt'`、`'et'`、`'gbr'`、`'hgb'`（HistGradientBoosting）；可选 `'xgb'`、`'lgbm'`（需额外安装对应库） |
| `output_dir` | `str / Path` | `None` | 输出根目录；写入 `<output_dir>/<run_name>/` |
| `run_name` | `str` | `None` | 子文件夹名称，默认等于 `model_type` |
| `cv` | `int` | `5` | 训练集内部 K 折稳定度折数（设为 `<= 1` 则跳过） |
| `compute_permutation` | `bool` | `True` | 是否计算 Permutation Importance |
| `n_estimators` | `int` | `100` | 集成树棵数（`'dt'` 不使用） |
| `max_depth` | `int` | `None` | 最大树深 |
| `min_samples_split` | `int` | `2` | 节点最小分裂样本数 |
| `min_samples_leaf` | `int` | `2` | 叶节点最小样本数 |
| `max_features` | `str/int/float` | `'sqrt'` | 分裂特征采样上限 |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **`predictions.csv`**：
   * 回归任务：`split` (`train`/`val`/`test`)、`sample_index`、`[id_col]`、`y_true`、`y_pred`、`residual`
   * 分类任务：`split`、`sample_index`、`[id_col]`、`y_true`、`y_pred` 及各类别概率列 `prob_<class>`
2. **`analysis/feature_importance.csv`**：`feature`、`mdi_importance`、`rank_mdi`、`permutation_mean`、`permutation_std`、`rank_permutation`、`cumulative_ratio`（注：`hgb` 无内置 MDI 属性，MDI 列与累积比例为缺失，主要依据 `permutation_mean` / `rank_permutation`）。
3. **`analysis/cv_scores.csv`**：训练集 K 折交叉验证明细（`fold`、`scoring`、`score`）。
4. **`run_manifest.json`**：结构化总账（含 `dataset_profile` 目标分布/类别分布摘要、OOB 得分、CV 均值/标准差、树复杂度摘要、审查报告与产物用途索引）。
5. **`run_report.md`**：自动生成的中文运行摘要报告（人类速览版）。
