"""模型图：统计含义保留在 options，图面控制来自按图型解析的 display。"""
from __future__ import annotations

import numpy as np
from matplotlib.colors import Normalize, to_rgba
from matplotlib import rcParams
from scipy import stats
import networkx as nx

from .common import numeric, categories, need, ordered_groups
from .display import line_style, point_style, series_color, get_colormap


def _opts(cfg):
    return cfg.get("options", {})


def _series_labels(cfg, names):
    labels = _opts(cfg).get("series_labels", names)
    need(isinstance(labels, list) and len(labels) == len(names), "series_labels 必须与 ys 列表等长。")
    return labels


def _groups(df, cfg):
    key = cfg["columns"].get("group")
    return ordered_groups(df, key) if key else [(None, df)]


def _reference_style(cfg, key):
    return {name: value for name, value in cfg["display"][key].items() if name != "enabled"}


def _normalization(values, cfg):
    """显式色标包含全部值；不允许不知情地截断极端数据。"""
    limits = cfg["display"]["colormap"].get("limits")
    lo, hi = float(np.min(values)), float(np.max(values))
    if limits is not None:
        need(isinstance(limits, list) and len(limits) == 2, "display.colormap.limits 应为[最小值,最大值]。")
        vmin, vmax = map(float, limits)
        need(np.isfinite([vmin, vmax]).all() and vmin < vmax, "色标范围必须是递增的有限数值。")
        need(vmin <= lo and hi <= vmax, "色标未覆盖全部数据；请扩大范围。")
    elif lo == hi:
        pad = max(0.5, abs(lo) * 0.05)
        vmin, vmax = lo - pad, hi + pad
    else:
        vmin, vmax = lo, hi
    return Normalize(vmin=vmin, vmax=vmax)


def _register_mappable(ax, artist, label):
    ax._mcm_mappable = artist
    ax._mcm_colorbar_label = label


def _annotate_points(df, cfg, ax, x, y):
    """只给选定ID加标签；其余观测仍完整绘制。"""
    block = cfg["display"].get("annotations", {})
    if not block.get("enabled", False):
        return
    c = cfg["columns"]
    need(bool(c.get("id")), "点标注需要 columns.id 对应对象标识列。")
    identifiers = categories(df, c["id"])
    need(len(set(identifiers)) == len(identifiers), "对象标识列必须唯一。")
    selected = block.get("ids", [])
    need(isinstance(selected, list) and len(selected) > 0, "点标注需填写非空 display.annotations.ids。")
    selected = [str(value) for value in selected]
    missing = sorted(set(selected) - set(identifiers))
    need(not missing, f"需要标注的对象ID不存在：{missing}")
    for i, identifier in enumerate(identifiers):
        if identifier in selected:
            ax.annotate(identifier, (x[i], y[i]), xytext=block["offset"],
                        textcoords="offset points", fontsize=block["font_size"],
                        color=block["color"], ha="center", va="bottom")


def prediction(df, cfg, ax):
    """同量同单位的可信观测与预测，等值线不是回归拟合线。"""
    c = cfg["columns"]
    all_values = numeric(df, [c["actual"], c["predicted"]])
    for i, (label, group) in enumerate(_groups(df, cfg)):
        values = numeric(group, [c["actual"], c["predicted"]])
        ax.scatter(values[:, 0], values[:, 1], **point_style(cfg, i), label=label)
    if cfg["display"]["identity_line"]["enabled"]:
        lo, hi = np.min(all_values), np.max(all_values)
        pad = (hi - lo) * 0.06 if hi > lo else max(1.0, abs(lo) * 0.05)
        limits = [lo - pad, hi + pad]
        ax.plot(limits, limits, **_reference_style(cfg, "identity_line"))
        ax.set(xlim=limits, ylim=limits)


def residual(df, cfg, ax):
    """只读取原残差，不在绘图时改算或变更符号定义。"""
    c, opts = cfg["columns"], _opts(cfg)
    definition = opts.get("residual_definition")
    need(isinstance(definition, str) and bool(definition.strip()), "残差图须设置 options.residual_definition。")
    numeric(df, [c["predicted"], c["residual"]])
    for i, (label, group) in enumerate(_groups(df, cfg)):
        values = numeric(group, [c["predicted"], c["residual"]])
        ax.scatter(values[:, 0], values[:, 1], **point_style(cfg, i), label=label)
    if cfg["display"]["zero_line"]["enabled"]:
        ax.axhline(0, **_reference_style(cfg, "zero_line"))


def qq(df, cfg, ax):
    """正态参考定义仍为样本均值和样本标准差，不新增分布或检验方法。"""
    values = numeric(df, cfg["columns"]["value"])[:, 0]
    need(len(values) >= 3, "QQ 图至少需要 3 个样本。")
    spread = np.std(values, ddof=1)
    need(spread > 0, "所有样本都相同，不能绘制有意义的正态 QQ 图。")
    theoretical, ordered = stats.probplot(values, dist="norm", fit=False)
    theoretical, ordered = np.asarray(theoretical), np.asarray(ordered)
    ax.scatter(theoretical, ordered, **point_style(cfg))
    if cfg["display"]["normal_line"]["enabled"]:
        ax.plot(theoretical[[0, -1]], np.mean(values) + spread * theoretical[[0, -1]],
                **_reference_style(cfg, "normal_line"))


def ecdf(df, cfg, ax):
    """完整样本的阶梯经验分布，不分箱、不平滑。"""
    c = cfg["columns"]
    numeric(df, c["value"])
    for i, (label, group) in enumerate(_groups(df, cfg)):
        values = np.sort(numeric(group, c["value"])[:, 0])
        x = np.r_[values[0], values]
        cumulative = np.r_[0, np.arange(1, len(values) + 1) / len(values)]
        ax.step(x, cumulative, where="post", **line_style(cfg, i), label=label)
    ax.set_ylim(-0.02, 1.03)


def tornado(df, cfg, ax):
    """原基准、参数低高设置、敏感性排序不变，仅开放图面样式。"""
    c, opts, d = cfg["columns"], _opts(cfg), cfg["display"]["tornado"]
    parameters = categories(df, c["parameter"])
    need(len(set(parameters)) == len(parameters), "敏感性参数名不能重复。")
    need("baseline" in opts, "龙卷风图必须提供 options.baseline 基准输出。")
    baseline = float(opts["baseline"])
    need(np.isfinite(baseline), "baseline 必须为有限数值。")
    values = numeric(df, [c["low"], c["high"]]) - baseline
    order = np.argsort(-np.max(np.abs(values), axis=1), kind="stable")
    parameters, values = parameters[order], values[order]
    positions = np.arange(len(values))
    left, right = values.min(axis=1), values.max(axis=1)
    ax.barh(positions, right - left, left=left, height=d["height"],
            color=d["fill_color"], alpha=d["alpha"], edgecolor=d["edgecolor"],
            linewidth=d["edgewidth"], zorder=2)
    ax.scatter(values[:, 0], positions, marker=d["low_marker"], s=d["point_area"],
               color=d["low_color"], label=opts.get("low_label", "Low setting"), zorder=3)
    ax.scatter(values[:, 1], positions, marker=d["high_marker"], s=d["point_area"],
               color=d["high_color"], label=opts.get("high_label", "High setting"), zorder=3)
    if cfg["display"]["zero_line"]["enabled"]:
        ax.axvline(0, **_reference_style(cfg, "zero_line"))
    annotation = cfg["display"]["annotations"]
    if annotation["enabled"]:
        for row, values_row in enumerate(values):
            for col, value in enumerate(values_row):
                offset = annotation["offset"]
                ax.annotate(format(value, annotation["format"]), (value, row),
                            xytext=(offset[0], abs(offset[1]) if col else -abs(offset[1])),
                            textcoords="offset points", ha="center", va="bottom" if col else "top",
                            color=annotation["color"], fontsize=annotation["font_size"])
    ax.set_yticks(positions, parameters)
    ax.invert_yaxis()
    lo, hi = min(0.0, float(values.min())), max(0.0, float(values.max()))
    pad = max(hi - lo, 1.0) * 0.08
    ax.set_xlim(lo - pad, hi + pad)


def radar(df, cfg, ax):
    """输入已统一方向的[0,1]指标；径向环和辐射线独立控制。"""
    c, d = cfg["columns"], cfg["display"]["radar"]
    metrics = categories(df, c["metric"])
    need(len(metrics) >= 3, "雷达图至少需要 3 个指标。")
    need(len(set(metrics)) == len(metrics), "雷达图指标名不能重复。")
    need(isinstance(c["ys"], list) and len(c["ys"]) >= 1, "ys 应为非空列名列表。")
    values = numeric(df, c["ys"])
    need(((values >= 0) & (values <= 1)).all(), "雷达图输入须已归一化到[0,1]并统一为越高越好。")
    angles = np.linspace(0, 2 * np.pi, len(metrics), endpoint=False)
    closed_angles = np.r_[angles, angles[0]]
    labels, fill = _series_labels(cfg, c["ys"]), cfg["display"]["fill"]
    for i, name in enumerate(c["ys"]):
        closed = np.r_[values[:, i], values[0, i]]
        ax.plot(closed_angles, closed, **line_style(cfg, i, key=name), label=labels[i])
        if fill["enabled"]:
            ax.fill(closed_angles, closed, color=series_color(cfg, i, key=name),
                    alpha=fill["alpha"], edgecolor=fill["edgecolor"], linewidth=fill["linewidth"])
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles, metrics)
    ax.set_ylim(0, 1)
    step = float(d["step"])
    need(0 < step <= 1 and np.isfinite(step), "雷达径向刻度间隔须在(0,1]内。")
    ax.set_yticks(np.arange(step, 1 + 1e-10, step), labels=[])
    ax.tick_params(axis="x", pad=d["label_pad"])
    # grid(False, color=...) 会被Matplotlib重新打开；关闭时不传样式参数。
    for axis, enabled in [(ax.yaxis, d["rings"]), (ax.xaxis, d["spokes"])]:
        if enabled:
            axis.grid(True, color="#AAAAAA", linewidth=0.8)
        else:
            axis.grid(False)
    if d["scale_label"]:
        ax.text(0.5, -0.15, f"Radial scale: 0–1 (step {step:g})", transform=ax.transAxes,
                ha="center", va="top", fontsize=d["scale_label_size"])
    theta = np.linspace(0, 2 * np.pi, 361)
    for ring in d["thresholds"]:
        if ring["enabled"]:
            ax.plot(theta, np.full(theta.size, ring["value"]),
                    **{key: value for key, value in ring.items() if key not in {"enabled", "value"}})


def _pareto_front(values, directions):
    """保留原O(n log n)扫描与相同坐标处理。"""
    transformed = values * np.array([1 if flag else -1 for flag in directions])
    order = np.lexsort((transformed[:, 1], transformed[:, 0]))
    nondominated = np.zeros(len(values), dtype=bool)
    best_y, best_x = np.inf, np.inf
    for index in order:
        x, y = transformed[index]
        if y < best_y:
            nondominated[index], best_y, best_x = True, y, x
        elif y == best_y and x == best_x:
            nondominated[index] = True
    return nondominated


def pareto(df, cfg, ax):
    """只强调输入候选中的非支配解，不改变集合或声称全局最优。"""
    c, opts, d = cfg["columns"], _opts(cfg), cfg["display"]["pareto"]
    values = numeric(df, [c["x"], c["y"]])
    directions = opts.get("minimize", [True, True])
    need(isinstance(directions, list) and len(directions) == 2 and all(isinstance(v, bool) for v in directions),
         "minimize 必须为两个布尔值，例如[true,true]。")
    nondominated = _pareto_front(values, directions)
    for i, (label, group) in enumerate(_groups(df, cfg)):
        group_values = numeric(group, [c["x"], c["y"]])
        ax.scatter(group_values[:, 0], group_values[:, 1], **point_style(cfg, i),
                   label=label if label is not None else "Candidates")
    front = np.unique(values[nondominated], axis=0)
    front = front[np.argsort(front[:, 0], kind="stable")]
    if d["connect_front"]:
        ax.plot(front[:, 0], front[:, 1], linestyle="--", linewidth=d["front_linewidth"],
                color=d["front_color"], alpha=0.8,
                label=None if d["highlight"] else "Candidate front connection")
    if d["highlight"]:
        ax.scatter(front[:, 0], front[:, 1], s=d["front_area"], facecolors="none",
                   edgecolors=d["front_color"], linewidths=d["front_linewidth"],
                   label="Nondominated candidates", zorder=4)
    _annotate_points(df, cfg, ax, values[:, 0], values[:, 1])


def convergence(df, cfg, ax):
    """曲线与标记仅改变显示，排序及已有log_y含义保持不变。"""
    c, opts = cfg["columns"], _opts(cfg)
    need(isinstance(c["ys"], list) and len(c["ys"]) >= 1, "ys 应为非空列名列表。")
    values = numeric(df, [c["x"], *c["ys"]])
    need(len(np.unique(values[:, 0])) == len(values), "迭代数 x 不能重复。")
    values = values[np.argsort(values[:, 0], kind="stable")]
    if opts.get("log_y", False):
        need((values[:, 1:] > 0).all(), "对数纵轴要求所有目标值严格大于0。")
        ax.set_yscale("log")
    for i, label in enumerate(_series_labels(cfg, c["ys"])):
        ax.plot(values[:, 0], values[:, i + 1], label=label, **line_style(cfg, i, key=c["ys"][i]))


def _grid(df, cfg):
    """完整规则网格；不增加插值、抽样或降采样。"""
    c = cfg["columns"]
    values = numeric(df, [c["x"], c["y"], c["z"]])
    unique_pairs = np.unique(values[:, :2], axis=0)
    need(len(unique_pairs) == len(values), "网格数据存在重复的(x,y)坐标。")
    xvalues, yvalues = np.unique(values[:, 0]), np.unique(values[:, 1])
    need(len(xvalues) >= 2 and len(yvalues) >= 2, "网格至少需要2个x和2个y。")
    need(len(values) == len(xvalues) * len(yvalues), "网格不完整：每个(x,y)组合须有且只有一个z。")
    xx, yy = np.meshgrid(xvalues, yvalues)
    zz = np.empty_like(xx, dtype=float)
    zz[np.searchsorted(yvalues, values[:, 1]), np.searchsorted(xvalues, values[:, 0])] = values[:, 2]
    return xx, yy, zz


def _contour_levels(zz, norm, options):
    levels = options.get("levels", 12)
    if isinstance(levels, list):
        levels = np.asarray(levels, dtype=float)
        need(len(levels) >= 2 and np.isfinite(levels).all() and (np.diff(levels) > 0).all(),
             "levels 边界必须有限且严格递增。")
        need(levels[0] <= zz.min() and levels[-1] >= zz.max(), "levels边界未覆盖全部z值。")
    else:
        need(isinstance(levels, int) and not isinstance(levels, bool) and levels >= 2,
             "levels应为至少2的整数或边界列表。")
        levels = np.linspace(norm.vmin, norm.vmax, levels + 1)
    return levels


def contour(df, cfg, ax):
    """等值层级保持既有定义，填充、轮廓和轮廓数字独立控制。"""
    xx, yy, zz = _grid(df, cfg)
    d = cfg["display"]["contour"]
    need(d["filled"] or d["lines"], "不能同时关闭等高线填充与全部轮廓线。")
    need(not d["labels"] or d["lines"], "开启等高线数字前须先开启轮廓线。")
    norm = _normalization(zz, cfg)
    levels = _contour_levels(zz, norm, _opts(cfg))
    image = None
    if d["filled"]:
        image = ax.contourf(xx, yy, zz, levels=levels, norm=norm, cmap=get_colormap(cfg))
    if d["lines"]:
        if d["line_color"] != "auto":
            kwargs = {"colors": d["line_color"]}
        elif d["filled"]:
            kwargs = {"colors": "#555555"}
        else:
            kwargs = {"cmap": get_colormap(cfg), "norm": norm}
        lines = ax.contour(xx, yy, zz, levels=levels, linewidths=d["line_width"], **kwargs)
        if d["labels"]:
            ax.clabel(lines, inline=True, fontsize=d["label_size"], fmt=lambda v: format(v, d["label_format"]))
        if image is None:
            image = lines
    _register_mappable(ax, image, _opts(cfg).get("z_label", "Response"))


def surface(df, cfg, ax):
    """完整网格的表面；视角、透明度、边线和坐标面背景可配。"""
    xx, yy, zz = _grid(df, cfg)
    d = cfg["display"]["surface"]
    image = ax.plot_surface(xx, yy, zz, cmap=get_colormap(cfg), norm=_normalization(zz, cfg),
                            rcount=zz.shape[0], ccount=zz.shape[1],
                            linewidth=d["edgewidth"] if d["edges"] else 0,
                            edgecolor=d["edgecolor"] if d["edges"] else "none",
                            antialiased=True, alpha=d["alpha"])
    ax.xaxis.set_rotate_label(False)
    ax.yaxis.set_rotate_label(False)
    ax.xaxis.labelpad = 15
    ax.yaxis.labelpad = 15
    ax.view_init(elev=d["elev"], azim=d["azim"])
    ax.grid(d["grid"])
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color(to_rgba(d["pane_color"]))
    _register_mappable(ax, image, _opts(cfg).get("z_label", "Response"))


def network(df, cfg, ax):
    """边定义与加权spring布局不变；有向图才出现方向箭头大小。"""
    c, opts, d = cfg["columns"], _opts(cfg), cfg["display"]["network"]
    sources, targets = categories(df, c["source"]), categories(df, c["target"])
    weights = numeric(df, c["weight"])[:, 0] if c.get("weight") else np.ones(len(df))
    need((weights > 0).all(), "网络边权必须严格大于0。")
    directed = opts.get("directed", False)
    need(isinstance(directed, bool), "directed 应为true或false。")
    edge_keys = list(zip(sources, targets))
    if not directed:
        edge_keys = [tuple(sorted(pair)) for pair in edge_keys]
    need(len(set(edge_keys)) == len(edge_keys), "边表存在重复边；无向A-B与B-A也算重复边。")
    graph = nx.DiGraph() if directed else nx.Graph()
    for source, target, weight in zip(sources, targets, weights):
        graph.add_edge(source, target, weight=float(weight))
    seed = opts.get("seed", 42)
    need(isinstance(seed, int) and not isinstance(seed, bool), "网络seed应为整数。")
    positions = nx.spring_layout(graph, seed=seed, weight="weight")
    widths = [d["edge_width_min"] + (d["edge_width_max"] - d["edge_width_min"]) * data["weight"] / weights.max()
              for _, _, data in graph.edges(data=True)]
    nx.draw_networkx_nodes(graph, positions, ax=ax, node_size=d["node_size"], node_color=d["node_color"],
                           edgecolors=d["node_edgecolor"], linewidths=d["node_edgewidth"])
    edge_options = ({"arrowsize": d["arrow_size"], "arrowstyle": "-|>", "connectionstyle": "arc3,rad=0.06"}
                    if directed else {"arrowstyle": "-"})
    nx.draw_networkx_edges(graph, positions, ax=ax, width=widths, alpha=d["edge_alpha"],
                           edge_color=d["edge_color"], arrows=True, node_size=d["node_size"], **edge_options)
    if d["labels"]:
        nx.draw_networkx_labels(graph, positions, ax=ax, font_size=d["label_size"],
                                font_family=rcParams["font.family"][0], font_color=d["label_color"])
    if d["weight_labels"]:
        labels = {(u, v): format(data["weight"], d["weight_format"]) for u, v, data in graph.edges(data=True)}
        nx.draw_networkx_edge_labels(graph, positions, ax=ax, edge_labels=labels,
                                     font_size=d["label_size"], font_color=d["edge_color"],
                                     font_family=rcParams["font.family"][0], bbox={"facecolor": "none", "edgecolor": "none"})
    ax.margins(0.17)
    ax.set_axis_off()


def spatial(df, cfg, ax):
    """同一平面坐标系的全部点，不自动投影或添加地理底图。"""
    c = cfg["columns"]
    coordinates = numeric(df, [c["x"], c["y"]])
    kwargs = point_style(cfg)
    if c.get("value"):
        values = numeric(df, c["value"])[:, 0]
        kwargs.pop("color", None)
        image = ax.scatter(coordinates[:, 0], coordinates[:, 1], c=values,
                            cmap=get_colormap(cfg), norm=_normalization(values, cfg), **kwargs)
        _register_mappable(ax, image, _opts(cfg).get("color_label", "Value"))
    else:
        ax.scatter(coordinates[:, 0], coordinates[:, 1], **kwargs)
    _annotate_points(df, cfg, ax, coordinates[:, 0], coordinates[:, 1])


def donut(df, cfg, ax):
    """原组成数据不变；开放环宽、旋转方向、中心与百分比文字。"""
    c, d = cfg["columns"], cfg["display"]["donut"]
    labels = categories(df, c["category"])
    values = numeric(df, c["value"])[:, 0]
    need(len(set(labels)) == len(labels), "环形图类别不能重复。")
    need((values >= 0).all() and values.sum() > 0, "环形图数值必须非负且总和大于0。")
    total = float(values.sum())
    result = ax.pie(values, colors=[series_color(cfg, i) for i in range(len(values))],
                    startangle=d["startangle"], counterclock=not d["clockwise"],
                    autopct=(lambda pct: format(pct / 100.0, d["percent_format"])) if d["percent"] else None,
                    pctdistance=d["percent_distance"],
                    wedgeprops={"width": d["width"], "edgecolor": d["edgecolor"], "linewidth": d["edgewidth"]})
    legend_labels = [f"{label} ({format(value / total, d['percent_format'])})" for label, value in zip(labels, values)]
    ax._mcm_legend_handles = (result[0], legend_labels)
    if d["center"]:
        content = [d["center_label"]] if d["center_label"] else []
        if d["total"]:
            content.append(f"{total:g}")
        if content:
            ax.text(0, 0, "\n".join(content), ha="center", va="center")
    ax.set_aspect("equal")
    ax.set_axis_off()


MODELS = {"prediction": prediction, "residual": residual, "qq": qq, "ecdf": ecdf,
          "tornado": tornado, "radar": radar, "pareto": pareto, "convergence": convergence,
          "contour": contour, "surface": surface, "network": network,
          "spatial": spatial, "donut": donut}
