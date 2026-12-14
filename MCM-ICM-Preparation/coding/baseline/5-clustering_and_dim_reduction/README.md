# 05 - 无监督聚类与降维基准模型 (Clustering & Dimension Reduction Baseline)

本模块负责无监督**分群画像**（`'kmeans'` / `'hierarchical'`）与**主成分降维指数构建**（`'pca'`），无需目标标签 $Y$，严格在训练集拟合标准化与聚类中心/投影矩阵后再应用到验证集/测试集。

---

## 一、 快速调用示例

```python
# 1. K-Means 聚类（n_clusters=None 时自动在 k_range 内按轮廓系数寻优）
runner_km = MCMUnsupervisedBaseline(
    train_data="data/train_features.csv",
    val_data="data/val_features.csv",   # 可选
    id_col="Region_ID",
    model_type="kmeans",                 # 或 'hierarchical', 'pca'
    output_dir="outputs/unsupervised",   # 自动保存到 outputs/unsupervised/kmeans/
).run()

# 2. PCA 主成分降维（保留 >=85% 累计解释方差）
runner_pca = MCMUnsupervisedBaseline(
    train_data="data/train_features.csv",
    id_col="Region_ID",
    model_type="pca",
    n_components=0.85,
    output_dir="outputs/unsupervised",
).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `train_data` | `str / Path / DataFrame` | **必填** | 训练数据（无需 `target_col`） |
| `val_data` / `test_data` | `str / Path / DataFrame` | `None` | 可选验证/测试数据（使用训练集中心/投影矩阵直接映射） |
| `feature_cols` | `list[str]` | `None` | 特征列；`None` 时自动使用除排除列外的全部列 |
| `id_col` | `str` | `None` | 实体标识列（不参与计算，结果表原样带回） |
| `model_type` | `str` | `'kmeans'` | `'kmeans'`、`'hierarchical'`、`'pca'` |
| `standardize` | `bool` | `True` | 仅在训练集拟合 `StandardScaler`（量纲不同时建议保持 `True`） |
| `n_clusters` | `int` | `None` | 聚类数；`None` 时在 `k_range` 内按 Silhouette Score 自动选优 |
| `k_range` | `tuple[int, int]` | `(2, 8)` | K 值寻优与对比评估范围 |
| `linkage` | `str` | `'ward'` | 层次聚类链接方式（`'ward'`, `'complete'`, `'average'`, `'single'`） |
| `n_components` | `int / float` | `0.85` | PCA 保留维数（整数）或累计方差解释率阈值（如 `0.85`） |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

* **聚类模式 (`'kmeans'` / `'hierarchical'`)**：
  1. **`cluster_assignments.csv`**：`split`、`sample_index`、`[id_col]`、`cluster_id`、`dist_to_assigned_center` 及到各簇距离。
  2. **`analysis/cluster_profiles.csv`**：训练集每个簇的样本数、占比及各原始特征均值（簇画像命名依据）。
  3. **`analysis/cluster_centers.csv`**：标准化空间与原始空间的簇中心坐标。
  4. **`analysis/k_selection.csv`**：不同 $K$ 下的 WCSS、Silhouette、Calinski-Harabasz、Davies-Bouldin 对比表。
* **降维模式 (`'pca'`)**：
  1. **`pca_scores.csv`**：`split`、`sample_index`、`[id_col]`、`PC1...PCr` 与 `reconstruction_mse`。
  2. **`analysis/explained_variance.csv`**：特征值、方差解释率与累计贡献率。
  3. **`analysis/loadings.csv`**：载荷矩阵与特征共同度 `communality`。
* **通用双总账**：**`run_manifest.json`** + **`run_report.md`**。
