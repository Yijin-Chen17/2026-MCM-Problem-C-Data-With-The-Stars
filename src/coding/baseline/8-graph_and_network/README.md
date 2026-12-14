# 08 - 图论与网络流基准模型 (Graph & Network Baseline)

本模块是 B 题交通路网、物流调度、供应链及基础设施连通规划的核心网络分析 Baseline（基于 `NetworkX`），支持从边列表 CSV 或空间距离矩阵直接建图，单次执行 `'shortest_path'`、`'centrality'`、`'max_flow'`、`'min_cost_flow'` 或 `'mst'`。

---

## 一、 快速调用示例

```python
# 1. 最短路径分析 (正权自动 Dijkstra，负权自动切换 Bellman-Ford)
runner_sp = MCMGraphNetworkBaseline(
    edges_data="data/edges.csv",       # 列: source, target, weight, [capacity, cost]
    model_type="shortest_path",
    directed=True,
    source_node="Hub_S",               # 不传 target_node 则求单源到全图最短路
    output_dir="outputs/network",
).run()

# 2. 最大流与最小割瓶颈边识别
runner_mf = MCMGraphNetworkBaseline(
    edges_data="data/edges.csv",
    model_type="max_flow",
    directed=True,
    source_node="Hub_S",
    target_node="Hub_T",
    output_dir="outputs/network",
).run()

# 3. 最小费用流 (需提供 nodes.csv 含 demand 列，且 sum(demand) == 0)
runner_mcf = MCMGraphNetworkBaseline(
    edges_data="data/edges.csv",
    nodes_data="data/nodes.csv",
    model_type="min_cost_flow",
    directed=True,
    output_dir="outputs/network",
).run()
```

---

## 二、 核心参数说明

| 参数名 | 类型 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `edges_data` | `str/Path/DF/ndarray` | **必填** | 边列表 CSV（或开启 `adjacency_matrix=True` 时传邻接/距离方阵） |
| `nodes_data` | `str / Path / DataFrame` | `None` | 节点表（`'min_cost_flow'` 时必填，含 `demand` 列） |
| `model_type` | `str` | `'shortest_path'` | `'shortest_path'`、`'centrality'`、`'max_flow'`、`'min_cost_flow'`、`'mst'` |
| `directed` | `bool` | `False` | 是否构建有向图 |
| `adjacency_matrix` | `bool` | `False` | 是否将 `edges_data` 按空间距离/邻接方阵解析 |
| `source_node` / `target_node` | `Any` | `None` | 最短路起终点 / 最大流源汇点 |
| `weight_col` / `capacity_col` / `cost_col` | `str` | `'weight'/'capacity'/'cost'` | 边属性列名 |

---

## 三、 落盘文件清单 (`<output_dir>/<run_name>/`)

1. **主结果表**（按所选 `model_type` 生成对应表格）：
   * `'shortest_path'` → `shortest_paths.csv`（`source, target, reachable, distance, hop_count, path`）
   * `'centrality'` → `centrality_ranking.csv`（度、加权度、介数、接近、PageRank、`hub_rank`）
   * `'max_flow'` → `edge_flows.csv`（含 `utilization`、`is_saturated` 与瓶颈割边标记 `in_min_cut`）
   * `'min_cost_flow'` → `edge_flows.csv`（含 `flow`、`unit_cost`、`flow_cost`）
   * `'mst'` → `mst_edges.csv`（最小生成树边清单与累计权值 `cum_weight`）
2. **`analysis/node_metrics.csv`**：全图节点的度、介数、接近、PageRank 与连通分量 ID。
3. **`analysis/component_summary.csv`**：网络连通分量规模统计。
4. **`run_manifest.json`** + **`run_report.md`**：双总账（网络规模/密度/连通性、任务核心指标与枢纽节点预览）。
