"""
MCM/ICM Baseline Series: 08 - Graph & Network Analysis Baseline (纯数据处理与网络建模产出)

核心职责（已剥离绘图、LaTeX 与下游通用评估，独立单文件设计）：
1. 接收网络边列表 CSV/DataFrame（及可选节点属性/供需表），或直接从距离/邻接矩阵建图；
2. 执行图拓扑与属性审查（阻断 NaN/±Inf、负权环、供需不守恒、缺源汇点；提示自环、重边、不可达分量等）；
3. 支持单次选择一种图论/网络流基准任务：
   - 'shortest_path': 最短路径（非负权自动 Dijkstra，含负权自动切换 Bellman-Ford 并检负环）
   - 'centrality':    核心枢纽与节点中心性排序（度、加权度、介数、接近、PageRank）
   - 'max_flow':      最大流与最小割瓶颈边识别
   - 'min_cost_flow': 最小费用流（结合节点供需 demand 与边容量/单位费用）
   - 'mst':           最小生成树 / 最小生成森林（低成本连通基础设施规划）
4. 产出对应主结果表（shortest_paths / centrality_ranking / edge_flows / mst_edges.csv）、
   全图节点指标表 node_metrics.csv、连通分量表 component_summary.csv 与双总账。
"""

import json
import warnings
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import networkx as nx
import numpy as np
import pandas as pd


class MCMGraphNetworkBaseline:
    """
    图论与网络流基准流水线（NetworkX 后端 + 拓扑/路径/流分配与枢纽分析导出）
    """

    MODEL_FAMILIES = {"shortest_path", "centrality", "max_flow", "min_cost_flow", "mst"}

    def __init__(
        self,
        edges_data: Union[str, Path, pd.DataFrame, np.ndarray],
        nodes_data: Optional[Union[str, Path, pd.DataFrame]] = None,
        model_type: str = "shortest_path",        # 'shortest_path', 'centrality', 'max_flow', 'min_cost_flow', 'mst'
        directed: bool = False,
        adjacency_matrix: bool = False,           # 若为 True，则把 edges_data 作为 (N, N) 邻接/距离矩阵建图
        node_names: Optional[List[str]] = None,   # adjacency_matrix=True 时可选节点名列表
        source_col: str = "source",
        target_col: str = "target",
        weight_col: str = "weight",
        capacity_col: str = "capacity",
        cost_col: str = "cost",
        node_col: str = "node",
        demand_col: str = "demand",
        source_node: Optional[Any] = None,        # shortest_path / max_flow 起点
        target_node: Optional[Any] = None,        # shortest_path / max_flow 终点
        output_dir: Optional[Union[str, Path]] = None,
        run_name: Optional[str] = None,
    ):
        """
        初始化图论与网络流基准模型。
        """
        model_clean = model_type.lower()
        if model_clean not in self.MODEL_FAMILIES:
            raise ValueError(f"未知的 model_type: '{model_type}'，单次只支持选择: {sorted(self.MODEL_FAMILIES)}")

        self.model_type = model_clean
        self.directed = directed
        self.adjacency_matrix = adjacency_matrix
        self.node_names = node_names
        self.source_col = source_col
        self.target_col = target_col
        self.weight_col = weight_col
        self.capacity_col = capacity_col
        self.cost_col = cost_col
        self.node_col = node_col
        self.demand_col = demand_col
        self.source_node = source_node
        self.target_node = target_node
        self.output_dir = Path(output_dir) if output_dir is not None else None
        self.run_name = run_name or self.model_type

        self.input_sources: Dict[str, Optional[str]] = {}
        self.audit_report: Dict[str, Any] = {"advisories": []}

        # 1. 加载并规整边数据与节点数据
        self.edges_df = self._load_edges(edges_data)
        self.nodes_df: Optional[pd.DataFrame] = None
        if nodes_data is not None:
            self.nodes_df, n_src = self._load_table(nodes_data, "nodes_data")
            self.input_sources["nodes"] = n_src

        # 2. 构建图并执行审查
        self.graph, self.effective_directed = self._audit_and_build_graph()

        # 3. 结果容器
        self.main_result_df: Optional[pd.DataFrame] = None
        self.main_result_filename: str = "results.csv"
        self.node_metrics_df: Optional[pd.DataFrame] = None
        self.component_summary_df: Optional[pd.DataFrame] = None
        self.model_diagnostics: Dict[str, Any] = {}
        self.run_manifest: Dict[str, Any] = {}
        self.saved_paths: Dict[str, str] = {}

    @staticmethod
    def _load_table(data: Union[str, Path, pd.DataFrame], name: str) -> Tuple[pd.DataFrame, Optional[str]]:
        if isinstance(data, pd.DataFrame):
            return data.copy(), None
        if isinstance(data, (str, Path)):
            p = Path(data)
            if not p.exists():
                raise FileNotFoundError(f"[{name}] 未找到输入文件: {p.resolve()}")
            if p.suffix.lower() != ".csv":
                raise ValueError(f"[{name}] 仅支持 .csv 文件输入，收到: {p.name}")
            return pd.read_csv(p), str(p)
        raise TypeError(f"[{name}] 不支持的输入类型 {type(data).__name__}")

    def _load_edges(self, edges_data: Union[str, Path, pd.DataFrame, np.ndarray]) -> pd.DataFrame:
        if self.adjacency_matrix:
            if isinstance(edges_data, (str, Path)):
                df_m, src = self._load_table(edges_data, "adjacency_matrix")
                self.input_sources["edges"] = src
                if not pd.api.types.is_numeric_dtype(df_m.iloc[:, 0]):
                    names = [str(x) for x in df_m.iloc[:, 0]]
                    mat = df_m.iloc[:, 1:].to_numpy(dtype=float)
                else:
                    names = list(self.node_names) if self.node_names else [str(c) for c in df_m.columns]
                    mat = df_m.to_numpy(dtype=float)
            elif isinstance(edges_data, pd.DataFrame):
                self.input_sources["edges"] = "In-Memory Adjacency DataFrame"
                names = list(self.node_names) if self.node_names else [str(c) for c in edges_data.columns]
                mat = edges_data.to_numpy(dtype=float)
            else:
                self.input_sources["edges"] = "In-Memory Adjacency Matrix"
                mat = np.asarray(edges_data, dtype=float)
                names = list(self.node_names) if self.node_names else [f"N_{i}" for i in range(mat.shape[0])]

            if mat.ndim != 2 or mat.shape[0] != mat.shape[1]:
                raise ValueError(f"[审查拦截] 邻接/距离矩阵必须为方阵，收到 {mat.shape}。")
            if len(names) != mat.shape[0]:
                raise ValueError(f"[审查拦截] node_names 长度 ({len(names)}) 与矩阵维数 ({mat.shape[0]}) 不匹配。")

            rows = []
            n = mat.shape[0]
            for i in range(n):
                j_start = 0 if self.directed else i + 1
                for j in range(j_start, n):
                    if i == j:
                        continue
                    w = float(mat[i, j])
                    if np.isfinite(w) and w > 0:
                        rows.append({self.source_col: names[i], self.target_col: names[j], self.weight_col: w})
            return pd.DataFrame(rows)

        df_e, e_src = self._load_table(edges_data, "edges_data")
        self.input_sources["edges"] = e_src
        return df_e

    def _advise(self, code: str, msg: str, hint: str):
        self.audit_report["advisories"].append({"code": code, "message": msg, "suggestion": hint})
        warnings.warn(f"[图网络审查提示 | {code}] {msg} 建议: {hint}", UserWarning, stacklevel=3)

    def _audit_and_build_graph(self) -> Tuple[Union[nx.Graph, nx.DiGraph], bool]:
        if self.edges_df.empty:
            raise ValueError("[审查拦截] 边数据表 edges_data 为空。")
        for req in (self.source_col, self.target_col):
            if req not in self.edges_df.columns:
                raise KeyError(f"[审查拦截] edges_data 缺少必要列 '{req}'。")
        if self.edges_df[[self.source_col, self.target_col]].isna().any().any():
            raise ValueError("[审查拦截] edges_data 的起点或终点列存在缺失值 (NaN)。")

        # 确定图的有向性
        eff_directed = self.directed
        if self.model_type == "min_cost_flow" and not eff_directed:
            self._advise(
                "MIN_COST_FLOW_DIRECTED_PROJECTION",
                "min_cost_flow 需在有向图上运行，当前 directed=False。",
                "将自动把每条无向边展开为双向对称有向弧；如原本是有向流网络请显式设置 directed=True。",
            )
            eff_directed = True
        elif self.model_type == "mst" and eff_directed:
            self._advise(
                "MST_UNDIRECTED_PROJECTION",
                "mst（最小生成树）定义在无向图上，当前 directed=True。",
                "将自动投影为无向图计算连通最小生成树。",
            )
            eff_directed = False

        # 检查数值属性列
        attr_cols = [c for c in (self.weight_col, self.capacity_col, self.cost_col) if c in self.edges_df.columns]
        for c in attr_cols:
            if not pd.api.types.is_numeric_dtype(self.edges_df[c]):
                raise TypeError(f"[审查拦截] 边属性列 '{c}' 必须为数值类型。")
            if self.edges_df[c].isna().any() or np.isinf(self.edges_df[c].values).any():
                raise ValueError(f"[审查拦截] 边属性列 '{c}' 存在 NaN 或 ±Inf 异常值。")

        has_weight = self.weight_col in self.edges_df.columns
        has_cap = self.capacity_col in self.edges_df.columns
        has_cost = self.cost_col in self.edges_df.columns

        if not has_weight:
            self._advise(
                "DEFAULT_UNIT_WEIGHT",
                f"未检测到边权列 '{self.weight_col}'，将按默认单位权重 1.0 建图。",
                "如为带权网络请确保边权列名与 weight_col 一致。",
            )
        if self.model_type in {"max_flow", "min_cost_flow"} and not has_cap:
            self._advise(
                "FALLBACK_CAPACITY_FROM_WEIGHT",
                f"未检测到容量列 '{self.capacity_col}'，将暂时复用 '{self.weight_col if has_weight else '1.0'}' 作为边容量。",
                "建议在 edges_data 中显式提供 capacity 列。",
            )

        G: Union[nx.Graph, nx.DiGraph] = nx.DiGraph() if eff_directed else nx.Graph()

        # 先导入节点与供需属性
        if self.nodes_df is not None:
            if self.node_col not in self.nodes_df.columns:
                raise KeyError(f"[审查拦截] nodes_data 缺少节点列 '{self.node_col}'。")
            for _, row in self.nodes_df.iterrows():
                nid = row[self.node_col]
                attrs = {k: row[k] for k in self.nodes_df.columns if k != self.node_col}
                G.add_node(nid, **attrs)

        n_self_loops = 0
        n_duplicates = 0

        def _add_edge_safe(u, v, w_val: float, cap_val: float, cost_val: float):
            nonlocal n_duplicates
            if G.has_edge(u, v):
                n_duplicates += 1
            G.add_edge(u, v, weight=w_val, capacity=cap_val, cost=cost_val)

        for _, row in self.edges_df.iterrows():
            u = row[self.source_col]
            v = row[self.target_col]
            if u == v:
                n_self_loops += 1
            w_val = float(row[self.weight_col]) if has_weight else 1.0
            cap_val = float(row[self.capacity_col]) if has_cap else w_val
            cost_val = float(row[self.cost_col]) if has_cost else w_val

            _add_edge_safe(u, v, w_val, cap_val, cost_val)
            if self.model_type == "min_cost_flow" and not self.directed and u != v:
                _add_edge_safe(v, u, w_val, cap_val, cost_val)

        if n_self_loops > 0:
            self._advise("SELF_LOOPS", f"检测到 {n_self_loops} 条自环边 (u == v)。", "若非物理需要建议上游过滤。")
        if n_duplicates > 0:
            self._advise(
                "PARALLEL_EDGES_OVERWRITTEN",
                f"检测到 {n_duplicates} 条重复重边，简单图已按最后一条记录保留。",
                "若需累加容量或保留最短边，请在上游先按 (source, target) 聚合。",
            )

        # 任务专属前置检查
        if self.model_type in {"max_flow", "min_cost_flow"}:
            caps = [d["capacity"] for _, _, d in G.edges(data=True)]
            if any(c < 0 for c in caps):
                raise ValueError("[审查拦截] 网络流模型的边容量 capacity 不能为负数。")

        if self.model_type == "max_flow":
            if self.source_node is None or self.target_node is None:
                raise ValueError("[审查拦截] model_type='max_flow' 必须同时指定 source_node 与 target_node。")
            for nd in (self.source_node, self.target_node):
                if nd not in G:
                    raise KeyError(f"[审查拦截] 节点 '{nd}' 不在图中。")
            if self.source_node == self.target_node:
                raise ValueError("[审查拦截] source_node 与 target_node 不能相同。")

        if self.model_type == "min_cost_flow":
            if self.nodes_df is None or self.demand_col not in self.nodes_df.columns:
                raise ValueError(f"[审查拦截] model_type='min_cost_flow' 必须提供包含 '{self.demand_col}' 列的 nodes_data。")
            for nid in G.nodes():
                if self.demand_col not in G.nodes[nid]:
                    G.nodes[nid][self.demand_col] = 0.0
            total_demand = sum(float(G.nodes[n][self.demand_col]) for n in G.nodes())
            if abs(total_demand) > 1e-6:
                raise ValueError(
                    f"[审查拦截] min_cost_flow 节点供需不守恒：sum({self.demand_col}) = {total_demand:.4f} != 0。"
                    f"（NetworkX 约定供给点为负值、需求点为正值，且总和必须为 0）。"
                )

        return G, eff_directed

    def _compute_node_metrics_and_components(self) -> Tuple[pd.DataFrame, pd.DataFrame, Dict[str, Any]]:
        G = self.graph
        n_nodes = G.number_of_nodes()
        n_edges = G.number_of_edges()

        # 连通分量
        if self.effective_directed:
            comps = list(nx.weakly_connected_components(G))
        else:
            comps = list(nx.connected_components(G))
        comps_sorted = sorted(comps, key=len, reverse=True)
        comp_map = {}
        comp_rows = []
        for cid, cset in enumerate(comps_sorted):
            for nd in cset:
                comp_map[nd] = cid
            sub = G.subgraph(cset)
            comp_rows.append({
                "component_id": cid,
                "n_nodes": len(cset),
                "n_edges": sub.number_of_edges(),
                "node_ratio": round(len(cset) / max(n_nodes, 1), 4),
            })

        # 节点中心性（含负权保护）
        deg = dict(G.degree())
        w_deg = dict(G.degree(weight="weight"))
        in_deg = dict(G.in_degree()) if self.effective_directed else None
        out_deg = dict(G.out_degree()) if self.effective_directed else None

        has_neg_w = any(d.get("weight", 1.0) <= 0 for _, _, d in G.edges(data=True))
        bw_weight = None if has_neg_w else "weight"
        betweenness = nx.betweenness_centrality(G, weight=bw_weight, normalized=True)
        closeness = nx.closeness_centrality(G, distance=None if has_neg_w else "weight")
        try:
            pagerank = nx.pagerank(G, weight=None if has_neg_w else "weight")
        except Exception:
            pagerank = {n: 1.0 / max(n_nodes, 1) for n in G.nodes()}

        node_rows = []
        for nd in G.nodes():
            rec: Dict[str, Any] = {
                "node": nd,
                "component_id": comp_map[nd],
                "degree": int(deg[nd]),
                "weighted_degree": float(w_deg[nd]),
            }
            if in_deg is not None and out_deg is not None:
                rec["in_degree"] = int(in_deg[nd])
                rec["out_degree"] = int(out_deg[nd])
            rec["betweenness"] = float(betweenness[nd])
            rec["closeness"] = float(closeness[nd])
            rec["pagerank"] = float(pagerank[nd])
            node_rows.append(rec)

        node_df = pd.DataFrame(node_rows)
        if not node_df.empty:
            node_df = node_df.sort_values(by=["betweenness", "pagerank"], ascending=False).reset_index(drop=True)
            node_df["hub_rank"] = np.arange(1, len(node_df) + 1)

        is_conn = len(comps_sorted) == 1 and n_nodes > 0
        avg_sp = None
        diam = None
        if is_conn and n_nodes <= 300 and not has_neg_w:
            try:
                avg_sp = round(float(nx.average_shortest_path_length(G, weight="weight")), 6)
                if not self.effective_directed:
                    diam = float(nx.diameter(G, weight="weight"))
            except Exception:
                pass

        net_summary = {
            "n_nodes": n_nodes,
            "n_edges": n_edges,
            "directed": self.effective_directed,
            "density": round(float(nx.density(G)), 6),
            "n_components": len(comps_sorted),
            "is_connected": is_conn,
            "avg_shortest_path_length": avg_sp,
            "diameter": diam,
        }
        return node_df, pd.DataFrame(comp_rows), net_summary

    def _run_shortest_path(self) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        G = self.graph
        has_neg = any(d["weight"] < 0 for _, _, d in G.edges(data=True))
        method = "bellman-ford" if has_neg else "dijkstra"
        if has_neg:
            self._advise(
                "NEGATIVE_EDGE_WEIGHTS",
                "检测到负权边，shortest_path 已自动从 Dijkstra 切换为 Bellman-Ford 算法。",
                "如出现负权环将阻断报错；无负环情形请核对负权重的物理含义。",
            )

        nodes_list = list(G.nodes())
        if self.source_node is not None and self.target_node is not None:
            for nd in (self.source_node, self.target_node):
                if nd not in G:
                    raise KeyError(f"[审查拦截] 节点 '{nd}' 不在图中。")
            pairs = [(self.source_node, self.target_node)]
        elif self.source_node is not None:
            if self.source_node not in G:
                raise KeyError(f"[审查拦截] 源节点 '{self.source_node}' 不在图中。")
            pairs = [(self.source_node, t) for t in nodes_list if t != self.source_node]
        else:
            if len(nodes_list) > 200:
                self._advise(
                    "LARGE_ALL_PAIRS_SHORTEST_PATH",
                    f"全源最短路节点数较多 ({len(nodes_list)})，将生成 {len(nodes_list) * (len(nodes_list) - 1)} 行路径表。",
                    "如只关心关键枢纽，建议显式传入 source_node。",
                )
            pairs = [(s, t) for s in nodes_list for t in nodes_list if s != t]

        rows = []
        n_unreachable = 0
        for s, t in pairs:
            try:
                path = nx.shortest_path(G, source=s, target=t, weight="weight", method=method)
                dist = float(nx.path_weight(G, path, weight="weight"))
                rows.append({
                    "source": s,
                    "target": t,
                    "reachable": True,
                    "distance": dist,
                    "hop_count": len(path) - 1,
                    "path": " -> ".join(str(x) for x in path),
                })
            except nx.NetworkXNoPath:
                n_unreachable += 1
                rows.append({
                    "source": s,
                    "target": t,
                    "reachable": False,
                    "distance": np.inf,
                    "hop_count": -1,
                    "path": "",
                })
            except nx.NetworkXUnbounded as exc:
                raise ValueError(f"[审查拦截] 图中检测到负权环，最短路无下界: {exc}") from exc

        df = pd.DataFrame(rows)
        reachable_dists = df.loc[df["reachable"], "distance"]
        diag = {
            "algorithm": method,
            "n_pairs_queried": len(pairs),
            "n_unreachable_pairs": n_unreachable,
            "mean_reachable_distance": round(float(reachable_dists.mean()), 6) if not reachable_dists.empty else None,
        }
        return df, diag

    def _run_max_flow(self) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        G = self.graph
        flow_val, flow_dict = nx.maximum_flow(G, self.source_node, self.target_node, capacity="capacity")
        cut_val, (s_set, t_set) = nx.minimum_cut(G, self.source_node, self.target_node, capacity="capacity")

        rows = []
        cut_edges = []
        for u, v, data in G.edges(data=True):
            cap = float(data["capacity"])
            if self.effective_directed:
                f_uv = float(flow_dict.get(u, {}).get(v, 0.0))
                in_cut = (u in s_set) and (v in t_set)
            else:
                f_uv = float(flow_dict.get(u, {}).get(v, 0.0))
                f_vu = float(flow_dict.get(v, {}).get(u, 0.0))
                f_uv = max(f_uv, f_vu)
                in_cut = ((u in s_set) and (v in t_set)) or ((v in s_set) and (u in t_set))

            util = (f_uv / cap) if cap > 1e-12 else 0.0
            is_sat = bool(cap > 1e-12 and abs(cap - f_uv) <= 1e-7)
            if in_cut:
                cut_edges.append(f"{u}->{v}")
            rows.append({
                "source": u,
                "target": v,
                "capacity": cap,
                "flow": f_uv,
                "utilization": round(util, 6),
                "is_saturated": is_sat,
                "in_min_cut": in_cut,
            })

        df = pd.DataFrame(rows).sort_values(by=["in_min_cut", "flow"], ascending=[False, False]).reset_index(drop=True)
        diag = {
            "source_node": str(self.source_node),
            "target_node": str(self.target_node),
            "max_flow_value": float(flow_val),
            "min_cut_value": float(cut_val),
            "n_min_cut_edges": len(cut_edges),
            "min_cut_edges": cut_edges,
        }
        return df, diag

    def _run_min_cost_flow(self) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        G = self.graph
        flow_dict = nx.min_cost_flow(G, demand=self.demand_col, capacity="capacity", weight="cost")
        total_cost = float(nx.cost_of_flow(G, flow_dict, weight="cost"))

        rows = []
        for u, v, data in G.edges(data=True):
            cap = float(data["capacity"])
            ucost = float(data["cost"])
            f_uv = float(flow_dict.get(u, {}).get(v, 0.0))
            util = (f_uv / cap) if cap > 1e-12 else 0.0
            rows.append({
                "source": u,
                "target": v,
                "capacity": cap,
                "unit_cost": ucost,
                "flow": f_uv,
                "flow_cost": f_uv * ucost,
                "utilization": round(util, 6),
                "is_saturated": bool(cap > 1e-12 and abs(cap - f_uv) <= 1e-7),
            })
        df = pd.DataFrame(rows).sort_values(by="flow", ascending=False).reset_index(drop=True)
        diag = {
            "total_min_cost": total_cost,
            "total_flow_dispatched": float(df["flow"].sum()),
            "n_active_arcs": int((df["flow"] > 1e-8).sum()),
        }
        return df, diag

    def _run_mst(self) -> Tuple[pd.DataFrame, Dict[str, Any]]:
        T = nx.minimum_spanning_tree(self.graph, weight="weight")
        rows = []
        for u, v, d in T.edges(data=True):
            rows.append({"source": u, "target": v, "weight": float(d["weight"])})
        df = pd.DataFrame(rows).sort_values(by="weight", ascending=True).reset_index(drop=True)
        df["cum_weight"] = df["weight"].cumsum() if not df.empty else pd.Series(dtype=float)
        diag = {
            "mst_edge_count": int(len(df)),
            "mst_total_weight": float(df["weight"].sum()) if not df.empty else 0.0,
            "is_spanning_tree_connected": bool(self.graph.number_of_nodes() > 0 and len(df) == self.graph.number_of_nodes() - 1),
        }
        return df, diag

    def fit(self) -> "MCMGraphNetworkBaseline":
        """执行图指标提取与指定的网络分析/优化求解任务。"""
        self.node_metrics_df, self.component_summary_df, net_summary = self._compute_node_metrics_and_components()

        task_diag: Dict[str, Any] = {}
        if self.model_type == "shortest_path":
            self.main_result_df, task_diag = self._run_shortest_path()
            self.main_result_filename = "shortest_paths.csv"
        elif self.model_type == "centrality":
            self.main_result_df = self.node_metrics_df.copy()
            self.main_result_filename = "centrality_ranking.csv"
            task_diag = {
                "top_hub_node": str(self.main_result_df.iloc[0]["node"]) if not self.main_result_df.empty else None,
                "top_betweenness": round(float(self.main_result_df.iloc[0]["betweenness"]), 6) if not self.main_result_df.empty else None,
            }
        elif self.model_type == "max_flow":
            self.main_result_df, task_diag = self._run_max_flow()
            self.main_result_filename = "edge_flows.csv"
        elif self.model_type == "min_cost_flow":
            self.main_result_df, task_diag = self._run_min_cost_flow()
            self.main_result_filename = "edge_flows.csv"
        elif self.model_type == "mst":
            self.main_result_df, task_diag = self._run_mst()
            self.main_result_filename = "mst_edges.csv"

        self.model_diagnostics = {
            "model_type": self.model_type,
            "network_summary": net_summary,
            "task_results": task_diag,
        }
        return self

    def _build_run_report_md(self, manifest: Dict[str, Any]) -> str:
        diag = manifest["intrinsic_diagnostics"]
        net = diag["network_summary"]
        task = diag["task_results"]
        advisories = manifest["audit_report"].get("advisories", [])
        lines = [
            f"# 图论与网络流 Baseline 运行记录 ({self.model_type.upper()} / {self.run_name})",
            "",
            f"- **执行时间**：`{manifest['run_info']['executed_at']}`",
            f"- **网络规模**：节点数 `{net['n_nodes']}` | 边数 `{net['n_edges']}` | 有向 `{net['directed']}` | 密度 `{net['density']}`",
            f"- **连通性**：连通分量 `{net['n_components']}` | 全图连通 `{net['is_connected']}` | 平均最短路 `{net['avg_shortest_path_length']}`",
            "",
            "## 1. 输入审查提示",
            "",
        ]
        if advisories:
            for item in advisories:
                lines.append(f"- **[{item['code']}]** {item['message']} *建议：{item['suggestion']}*")
        else:
            lines.append("- 全部图拓扑与输入审查通过，无异常提示。")

        lines.extend(["", "## 2. 任务核心结论", ""])
        for k, v in task.items():
            lines.append(f"- **`{k}`**：`{v}`")

        if self.node_metrics_df is not None and not self.node_metrics_df.empty:
            lines.extend([
                "",
                "### Top 5 关键枢纽节点 (`analysis/node_metrics.csv`)",
                "",
                "| Hub Rank | Node | Degree | Weighted Degree | Betweenness | PageRank |",
                "| ---: | :--- | ---: | ---: | ---: | ---: |",
            ])
            for _, r in self.node_metrics_df.head(5).iterrows():
                lines.append(
                    f"| {int(r['hub_rank'])} | `{r['node']}` | {int(r['degree'])} | {r['weighted_degree']:.2f} | {r['betweenness']:.4f} | {r['pagerank']:.4f} |"
                )

        lines.extend(["", "## 3. 产出文件清单", ""])
        for k, v in manifest["artifacts"].items():
            lines.append(f"- **`{k}`**：`{v}`")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sanitize_json(obj: Any) -> Any:
        if isinstance(obj, dict):
            return {str(k): MCMGraphNetworkBaseline._sanitize_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [MCMGraphNetworkBaseline._sanitize_json(v) for v in obj]
        if isinstance(obj, (np.floating, float)):
            val = float(obj)
            return None if (np.isnan(val) or np.isinf(val)) else val
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.ndarray):
            return [MCMGraphNetworkBaseline._sanitize_json(v) for v in obj.tolist()]
        if isinstance(obj, Path):
            return str(obj)
        return obj

    def save(self, output_dir: Optional[Union[str, Path]] = None) -> Dict[str, str]:
        if self.main_result_df is None:
            raise RuntimeError("尚无结果可保存，请先调用 fit() 或 run()。")

        target_root = Path(output_dir) if output_dir is not None else self.output_dir
        if target_root is None:
            raise ValueError("未指定 output_dir，请在初始化或 save() 时传入输出目录。")

        run_dir = target_root / self.run_name
        analysis_dir = run_dir / "analysis"
        analysis_dir.mkdir(parents=True, exist_ok=True)

        main_path = run_dir / self.main_result_filename
        node_path = analysis_dir / "node_metrics.csv"
        comp_path = analysis_dir / "component_summary.csv"
        manifest_path = run_dir / "run_manifest.json"
        report_path = run_dir / "run_report.md"

        self.main_result_df.to_csv(main_path, index=False, encoding="utf-8")
        self.node_metrics_df.to_csv(node_path, index=False, encoding="utf-8")
        self.component_summary_df.to_csv(comp_path, index=False, encoding="utf-8")

        paths = {
            Path(self.main_result_filename).stem: str(main_path),
            "node_metrics": str(node_path),
            "component_summary": str(comp_path),
            "manifest": str(manifest_path),
            "run_report": str(report_path),
        }
        manifest = {
            "run_info": {
                "baseline_family": "graph_and_network",
                "model_type": self.model_type,
                "run_name": self.run_name,
                "executed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            },
            "graph_profile": {
                "input_sources": self.input_sources,
                "directed_requested": self.directed,
                "directed_effective": self.effective_directed,
                "adjacency_matrix_mode": self.adjacency_matrix,
                "source_node": str(self.source_node) if self.source_node is not None else None,
                "target_node": str(self.target_node) if self.target_node is not None else None,
            },
            "audit_report": self.audit_report,
            "intrinsic_diagnostics": self.model_diagnostics,
            "artifacts": paths,
            "downstream_usage_guide": {
                "primary_result": f"读取 {self.main_result_filename} 获取路径/流分配/生成树/中心性主结果",
                "hub_identification": "读取 analysis/node_metrics.csv 获取全图枢纽节点排名与抗毁性靶点",
                "connectivity_audit": "读取 analysis/component_summary.csv 检查孤立分量与网络连通度",
            },
        }
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(self._sanitize_json(manifest), f, indent=2, ensure_ascii=False)
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(self._build_run_report_md(manifest))

        self.run_manifest = manifest
        self.saved_paths = paths
        return paths

    def run(self, output_dir: Optional[Union[str, Path]] = None) -> "MCMGraphNetworkBaseline":
        self.fit()
        if output_dir is not None or self.output_dir is not None:
            self.save(output_dir=output_dir)
        return self


# ==============================================================================
# 路径配置与运行示例
# ==============================================================================
if __name__ == "__main__":
    import tempfile

    EDGES_PATH = None
    NODES_PATH = None
    OUTPUT_DIR = None
    SELECTED_MODEL = "max_flow"  # 可选: 'shortest_path', 'centrality', 'max_flow', 'min_cost_flow', 'mst'

    if EDGES_PATH is None:
        edges_demo = pd.DataFrame([
            {"source": "Hub_S", "target": "Node_A", "weight": 4.0, "capacity": 15.0, "cost": 2.0},
            {"source": "Hub_S", "target": "Node_B", "weight": 2.0, "capacity": 12.0, "cost": 3.0},
            {"source": "Node_A", "target": "Node_B", "weight": 1.0, "capacity": 6.0, "cost": 1.0},
            {"source": "Node_A", "target": "Node_C", "weight": 5.0, "capacity": 10.0, "cost": 4.0},
            {"source": "Node_B", "target": "Node_D", "weight": 3.0, "capacity": 10.0, "cost": 2.0},
            {"source": "Node_C", "target": "Hub_T", "weight": 2.0, "capacity": 12.0, "cost": 2.0},
            {"source": "Node_D", "target": "Hub_T", "weight": 4.0, "capacity": 8.0, "cost": 1.5},
            {"source": "Node_C", "target": "Node_D", "weight": 2.0, "capacity": 5.0, "cost": 1.0},
        ])
        nodes_demo = pd.DataFrame([
            {"node": "Hub_S", "demand": -16.0},
            {"node": "Node_A", "demand": 0.0},
            {"node": "Node_B", "demand": 0.0},
            {"node": "Node_C", "demand": 0.0},
            {"node": "Node_D", "demand": 0.0},
            {"node": "Hub_T", "demand": 16.0},
        ])

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)
            edges_demo.to_csv(tmp_path / "edges.csv", index=False)
            nodes_demo.to_csv(tmp_path / "nodes.csv", index=False)

            r_sp = MCMGraphNetworkBaseline(
                edges_data=tmp_path / "edges.csv",
                model_type="shortest_path",
                directed=True,
                source_node="Hub_S",
                output_dir=tmp_path / "outputs",
            ).run()
            print("[✓] shortest_path 演示产出：")
            print(r_sp.main_result_df.to_string(index=False))

            r_mf = MCMGraphNetworkBaseline(
                edges_data=tmp_path / "edges.csv",
                model_type="max_flow",
                directed=True,
                source_node="Hub_S",
                target_node="Hub_T",
                output_dir=tmp_path / "outputs",
            ).run()
            print("\n[✓] max_flow 演示产出（最大流 =", r_mf.model_diagnostics["task_results"]["max_flow_value"], "）：")
            print(r_mf.main_result_df.to_string(index=False))

            r_mcf = MCMGraphNetworkBaseline(
                edges_data=tmp_path / "edges.csv",
                nodes_data=tmp_path / "nodes.csv",
                model_type="min_cost_flow",
                directed=True,
                output_dir=tmp_path / "outputs",
            ).run()
            print("\n[✓] min_cost_flow 演示总费用:", r_mcf.model_diagnostics["task_results"]["total_min_cost"])
    else:
        runner = MCMGraphNetworkBaseline(
            edges_data=EDGES_PATH,
            nodes_data=NODES_PATH,
            model_type=SELECTED_MODEL,
            output_dir=OUTPUT_DIR or "outputs/graph_network",
        ).run()
        print("[✓] 运行完成，产出文件：", runner.saved_paths)
