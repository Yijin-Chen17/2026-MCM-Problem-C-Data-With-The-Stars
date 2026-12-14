# 最短路径（Shortest Path）

## 应用场景

在交通、物流、通信或依赖网络中，寻找源点到目的点的最小累计成本路径。节点表示地点/状态，边权可表示距离、时间、费用或风险；权重的业务含义必须一致。

## 优势与局限

- **优势**：图表示能直接编码网络拓扑；路径最优性含义明确；稀疏图上可高效计算。
- **局限**：静态边权不能表达拥堵反馈等动态过程；最优路径依赖所定义的权重；负权边使 Dijkstra 不适用，负权环也会使有限最短路不存在。

## 数学定义与 Dijkstra 算法

令有向图 $G=(V,E)$，边权函数 $w:E\to\mathbb{R}$，源点为 $s$。从 $s$ 到节点 $v$ 的路径 $P$ 的长度定义为 $L(P)=\sum_{e\in P}w(e)$；最短距离为

$$d(s,v)=\min_{P:s\leadsto v}L(P),$$

若不存在可达路径则 $d(s,v)=+\infty$。Dijkstra 算法适用于所有边权非负的情形。初始化 $d(s)=0$、其余节点距离为 $+\infty$；每轮从未确定节点中取暂定距离最小者 $u$，并对其出边 $(u,v)$ 松弛：

$$d(v)\leftarrow\min\{d(v),d(u)+w(u,v)\}.$$

记录使距离变小的前驱节点即可恢复路径。由于边权非负，已取出的最小暂定距离不会再被更短路径改写，因此可以确定该节点距离。设 $|V|$ 和 $|E|$ 分别为节点数与边数；使用二叉堆的常见实现复杂度为 $O((|V|+|E|)\log|V|)$。

## 相关方法与选型

- **Bellman–Ford**：允许负权边；可检测负权环，复杂度通常为 $O(|V||E|)$。
- **Floyd–Warshall**：求所有节点对最短距离，适合节点数较小的稠密图，复杂度 $O(|V|^3)$。
- **A* 搜索**：用启发函数 $h(v)$ 引导单源搜索；启发函数可采纳时可保持最优性。
- 若边权是距离、时间等需注意单位统一；若目标是多目标权衡，应定义透明的综合边权或求 Pareto 路径。

## 参考文献与 BibTeX

Dijkstra, E. W. (1959). A Note on Two Problems in Connexion with Graphs. *Numerische Mathematik*, 1, 269–271. [DOI](https://doi.org/10.1007/BF01386390) · [原文 PDF](https://www.cs.yale.edu/homes/lans/readings/routing/dijkstra-routing-1959.pdf)

```bibtex
@article{Dijkstra1959GraphProblems,
  author  = {Dijkstra, Edsger W.},
  title   = {A Note on Two Problems in Connexion with Graphs},
  journal = {Numerische Mathematik},
  volume  = {1},
  pages   = {269--271},
  year    = {1959},
  doi     = {10.1007/BF01386390}
}
```
