# 06 - 综合评价与多准则决策基准模型 (Evaluation & Decision Baseline)

本模块适用于无监督综合评价打分、排名与方案比选（C 题与 B 题通用），支持单次选择 `'entropy_topsis'`、`'critic_topsis'`、`'ahp'`、`'ahp_topsis'` 或 `'gra'`，内置正向化映射、AHP 一致性检验与权重扰动敏感性分析。

---

## 一、 快速调用示例

```python
# 1. 熵权法 + TOPSIS 客观综合评价
runner_ent = MCMEvaluationDecisionBaseline(
    data="data/cities_indicators.csv",
    id_col="City",
    model_type="entropy_topsis",
    directions={
        "GDP_Per_Capita": "benefit",               # 越大越好
        "PM25_Emission": "cost",                   # 越小越好
        "Water_Temp": ("interval", (20.0, 25.0)),  # 区间最优型
    },
    output_dir="outputs/evaluation",
).run()

# 2. AHP 主观赋权 + 熵权组合 TOPSIS
runner_ahp = MCMEvaluationDecisionBaseline(
    data="data/cities_indicators.csv",
    id_col="City",
    model_type="ahp_topsis",
    directions=dirs,
    ahp_matrix="data/ahp_judgement_matrix.csv",
    hybrid_objective_method="entropy",             # 可选主客观结合
    ahp_weight_ratio=0.5,
    output_dir="outputs/evaluation",
).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `data` | `str / Path / DataFrame` | **必填** | 待评价数据（每行一个对象/方案） |
| `indicator_cols` | `list[str]` | `None` | 评价指标列；`None` 时自动使用除排除列外的全部列 |
| `id_col` | `str` | `None` | 评价对象名称/ID 列 |
| `model_type` | `str` | `'entropy_topsis'` | `'entropy_topsis'`、`'critic_topsis'`、`'ahp'`、`'ahp_topsis'`、`'gra'` |
| `directions` | `dict` | `None` | 指标方向（`'benefit'`, `'cost'`, `('interval', (q1, q2))`）；未传默认全 `'benefit'` 并警告 |
| `topsis_norm_mode` | `str` | `'vector'` | TOPSIS 规范化方式：`'vector'`（向量规范化）或 `'minmax'` |
| `ahp_matrix` | `str/Path/DF/array` | `None` | AHP 判断矩阵（`model_type` 含 `'ahp'` 时必填） |
| `hybrid_objective_method` | `str` | `None` | `'ahp_topsis'` 可选联合 `'entropy'` 或 `'critic'` 做主客观组合赋权 |
| `ahp_weight_ratio` | `float` | `0.5` | 主客观组合权重中主观 AHP 占比 |
| `gra_rho` | `float` | `0.5` | 灰色关联分辨系数 |
| `sensitivity_delta` | `float` | `0.10` | 权重扰动敏感性幅度（默认对每个指标分别做 $\pm 10\%$ 扰动并对比等权基准） |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **`scores_and_ranks.csv`**：`sample_index`、`[id_col]`、`dist_positive` ($D^+$)、`dist_negative` ($D^-$)、`composite_score`（得分）、`rank`（排名）。
2. **`analysis/weights.csv`**：`indicator`、`direction`、信息度量列（熵值/CRITIC/特征向量）、`weight`、`rank_weight`。
3. **`analysis/normalized_matrix.csv`**：正向化并规范化后的中间指标矩阵。
4. **`analysis/sensitivity_perturbation.csv`**：等权与单指标权重 $\pm\delta$ 扰动下的 Spearman / Kendall 秩相关与 Top-K 稳定性表。
5. **`run_manifest.json`** + **`run_report.md`**：双总账（含 AHP 一致性检验 `lambda_max/CI/RI/CR`、最高权重指标与稳健性结论）。
