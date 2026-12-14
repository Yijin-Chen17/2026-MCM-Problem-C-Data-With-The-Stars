# 08 - 图论与网络流基准指南 (GUIDE)

> 本文档面向 MCM/ICM 队员，梳理**最短路（Dijkstra / Bellman-Ford）、中心性枢纽识别、最大流-最小割定理、最小费用流与最小生成树**的数理背景与论文阐述规范。

---

## 一、 核心算法选型与理论背景

### 1. 最短路径（`model_type='shortest_path'`）
设图 $G=(V, E)$ 的边权为 $w(u, v)$：
* **非负边权（Dijkstra）**：以贪心松弛策略维护源点 $s$ 到各节点的暂定最短距离，时间复杂度 $O((|V|+|E|)\log|V|)$；
* **含负权边（Bellman-Ford）**：支持负边权并能检测负权环（本脚手架检测到负权时自动切换 Bellman-Ford）。

### 2. 核心枢纽识别（`model_type='centrality'` & `node_metrics.csv`）
* **度中心性 / 加权度**：衡量节点直接连接的邻接规模或总通量；
* **介数中心性（Betweenness）**：节点落在全图所有节点对最短路径上的比例——**介数越高，说明该节点越是跨区域流量的“咽喉枢纽”，蓄意破坏该节点对网络打击最大**；
* **接近中心性（Closeness）**：到全图其他节点平均最短距离的倒数，适合应急设施选址；
* **PageRank**：考虑邻居重要性的递归中心性。

### 3. 最大流与最小割瓶颈（`model_type='max_flow'`）
依据经典的 **Ford–Fulkerson 最大流最小割定理**：从源点 $S$ 到汇点 $T$ 的最大可行流流量，严格等于将 $S$ 与 $T$ 分离的最小容量割集之和。
* 在 `edge_flows.csv` 中，**`in_min_cut=True` 且 `is_saturated=True` 的边就是全网输送能力的绝对瓶颈路段**——扩容这些路段才能直接提升全网最大吞吐量！

### 4. 最小费用流与最小生成树（`'min_cost_flow'` / `'mst'`）
* **最小费用流**：在满足所有供需节点 `demand` 守恒（$\sum d_i = 0$，供给为负、需求为正）与边容量限制下，最小化总运输成本 $\sum_{(u,v)} c_{uv} f_{uv}$。
* **最小生成树（Kruskal）**：以最小总建造成本把无向图全部节点连通（$|V|-1$ 条边，无环）。

---

## 二、 论文写作模板 (English / LaTeX)

> **网络拓扑与最大流瓶颈论述**：
> "We abstract the transportation infrastructure as a capacitated directed graph $G = (V, E)$. Topological centrality diagnostics identify `Node_B` and `Node_A` as critical structural hubs with the highest betweenness centrality. Solving the maximum flow problem from `Hub_S` to `Hub_T` yields a maximum throughput capacity of $F_{\max} = 20.0$ units. By the Max-Flow Min-Cut Theorem, the saturated cut edges flagged by `in_min_cut=True` constitute the primary capacity bottlenecks; prioritizing capacity expansion along these bottleneck arcs yields immediate systemic throughput gains."
