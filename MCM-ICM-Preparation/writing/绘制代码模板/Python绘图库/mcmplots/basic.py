"""13种基础论文图；统计定义保持不变，网格/坐标/普通图例由共享显示层收尾。"""
from __future__ import annotations

import numpy as np
import pandas as pd
from matplotlib import colors as mcolors

from .common import categories, need, numeric, ordered_groups, require_columns
from .display import line_style, point_style, series_color, get_colormap


def _options(cfg):
    return cfg.get("options", {})


def _series_labels(cfg, names):
    labels = _options(cfg).get("series_labels", names)
    need(isinstance(labels, list) and len(labels) == len(names), "series_labels 必须与 columns.ys 等长。")
    need(all(isinstance(s, str) and s.strip() for s in labels), "系列名称必须是非空文字。")
    return labels


def _x_values(df, name, options):
    require_columns(df, name)
    if options.get("x_datetime", False):
        need(not df[name].isna().any(), "日期横轴不能有空值。")
        try:
            values = pd.to_datetime(df[name], errors="raise")
        except (ValueError, TypeError) as exc:
            raise ValueError("横轴日期无效；推荐 YYYY-MM-DD 格式。") from exc
        need(not values.isna().any(), "日期横轴不能有空值。")
        return values.to_numpy()
    return numeric(df, name)[:, 0]


def _unique_categories(df, name):
    values = categories(df, name)
    need(len(set(values)) == len(values), "类别列有重复；本图要求每个类别一行，请先按研究含义汇总。")
    return values


def _nonempty_series(names):
    need(isinstance(names, list) and names, "columns.ys 必须是非空列名列表。")
    need(len(set(names)) == len(names), "columns.ys 不能重复选择同一列。")


def _ordered_x(df, cfg):
    c, options = cfg["columns"], _options(cfg)
    x = _x_values(df, c["x"], options)
    need(len(x) >= 2, "趋势图至少需要两个横轴值。")
    need(len(np.unique(x)) == len(x), "趋势图横轴有重复，请先确定分组或聚合规则。")
    order = np.argsort(x, kind="stable") if options.get("sort", True) else np.arange(len(x))
    return x[order], order


def _annotation_style(cfg):
    a = cfg["display"].get("annotations", {})
    offset = a.get("offset", 4)
    delta = (0, offset) if np.isscalar(offset) else tuple(offset)
    color = a.get("color", "#222222")
    return a, delta, {"fontsize": a.get("font_size") or cfg["style"]["font_size"],
                      "color": "#222222" if color == "auto" else color}


def _bar_labels(ax, bars, values, cfg, center=False):
    a, delta, text = _annotation_style(cfg)
    if not a.get("enabled", False):
        return
    horizontal = getattr(ax, "_mcm_horizontal", False)
    for patch, value in zip(bars, values):
        x = patch.get_x() + patch.get_width() / 2
        y = patch.get_y() + patch.get_height() / 2
        ha, va = "center", "center"
        if not center:
            if horizontal:
                x = patch.get_x() + patch.get_width()
                ha = "left" if value >= 0 else "right"
            else:
                y = patch.get_y() + patch.get_height()
                va = "bottom" if value >= 0 else "top"
        ax.annotate(format(float(value), a.get("format", ".1f")), xy=(x, y),
                    xytext=delta, textcoords="offset points", ha=ha, va=va,
                    annotation_clip=False, clip_on=False, **text)


def _id_annotations(ax, df, xy, cfg):
    a, delta, text = _annotation_style(cfg)
    if not a.get("enabled", False):
        return
    need("id" in cfg["columns"], "按对象标注需设置 columns.id。")
    ids = categories(df, cfg["columns"]["id"])
    wanted = a.get("ids", [])
    need(isinstance(wanted, list) and wanted, "点图开启标注时需用 annotations.ids 明确要标注的对象。")
    wanted = [str(v) for v in wanted]
    need(len(set(ids)) == len(ids), "用于标注的对象ID必须唯一。")
    absent = set(wanted) - set(ids)
    need(not absent, f"标注ID不存在：{sorted(absent)}")
    for label in wanted:
        position = int(np.flatnonzero(ids == label)[0])
        ax.annotate(label, xy=xy[position], xytext=delta, textcoords="offset points",
                    ha="center", va="bottom", **text)


def line(df, cfg, ax):
    """标记间隔只减少标记，不减少曲线使用的观测。"""
    c, d = cfg["columns"], cfg["display"]
    _nonempty_series(c["ys"])
    x, order = _ordered_x(df, cfg)
    values = numeric(df, c["ys"])[order]
    need(d["line"]["enabled"] or d["markers"]["enabled"], "曲线和标记不能同时关闭。")
    if not d["line"]["enabled"]:
        need(d["markers"].get("every", 1) == 1, "关闭曲线时标记间隔必须为1，避免隐藏观测。")
    for i, label in enumerate(_series_labels(cfg, c["ys"])):
        style = line_style(cfg, i, c["ys"][i])
        no_line = style["linestyle"] is None or (isinstance(style["linestyle"], str)
                    and style["linestyle"] in {"None", "none", "", " "})
        no_marker = style["marker"] is None or (isinstance(style["marker"], str)
                      and style["marker"] in {"None", "none", "", " "})
        need(not(no_line and no_marker), f"系列 {c['ys'][i]} 的曲线和标记不能同时隐藏。")
        need(not no_line or style.get("markevery", 1) == 1,
             f"系列 {c['ys'][i]} 仅显示点时不能跳过标记。")
        ax.plot(x, values[:, i], label=label, **style)


def band(df, cfg, ax):
    """区间由提供者计算；这里只切换中心线、填充与边界的外观。"""
    c, options, d = cfg["columns"], _options(cfg), cfg["display"]
    interval = options.get("interval_label", "")
    need(isinstance(interval, str) and interval.strip(), "区间带必须填写 options.interval_label。")
    x, order = _ordered_x(df, cfg)
    y, lower, upper = numeric(df, [c["y"], c["lower"], c["upper"]])[order].T
    need(np.all((lower <= y) & (y <= upper)), "区间带必须满足 lower <= y <= upper。")
    fill, boundary = d["fill"], d["boundary"]
    marker_enabled = d["markers"]["enabled"]
    need(d["line"]["enabled"] or marker_enabled or fill["enabled"] or boundary["enabled"],
         "区间带所有数据元素不能同时关闭。")
    if not d["line"]["enabled"] and marker_enabled:
        need(d["markers"].get("every", 1) == 1, "区间带中心仅显示点时，标记间隔必须为1。")
    color = series_color(cfg, 0, c["y"])
    if fill["enabled"]:
        ax.fill_between(x, lower, upper, facecolor=color, alpha=fill["alpha"],
                        edgecolor=fill["edgecolor"], linewidth=fill["linewidth"], label=interval)
    if d["line"]["enabled"] or marker_enabled:
        ax.plot(x, y, label=options.get("series_label", c["y"]), **line_style(cfg, 0, c["y"]))
    if boundary["enabled"]:
        style = {k: boundary[k] for k in ("color", "linewidth", "linestyle")}
        ax.plot(x, lower, label=interval if not fill["enabled"] else "_nolegend_", **style)
        ax.plot(x, upper, **style)


def _normalization(values, cfg):
    limits = cfg["display"]["colormap"].get("limits")
    if limits is None:
        lo, hi = float(values.min()), float(values.max())
        if lo == hi:
            pad = max(1.0, abs(lo)) * 0.05
            lo, hi = lo - pad, hi + pad
    else:
        lo, hi = limits
        need(lo <= float(values.min()) + 1e-12 and hi >= float(values.max()) - 1e-12,
             "颜色范围未覆盖全部数据，请扩大 display.colormap.limits。")
    return mcolors.Normalize(lo, hi)


def _bubble_legend(ax, sizes, max_area, cfg):
    settings = cfg["display"]["size_legend"]
    if not settings["enabled"]:
        return
    requested = settings.get("values")
    if requested is None:
        requested = np.quantile(sizes, [0.25, 0.75]).tolist()
    reference = np.unique(np.asarray(requested, dtype=float))
    need(reference.ndim == 1 and reference.size and np.isfinite(reference).all() and np.all(reference > 0),
         "面积图例参考值必须是非空的有限正数列表。")
    handles = [ax.scatter([], [], s=value / sizes.max() * max_area,
                          facecolors="none", edgecolors="#444444", linewidths=0.8)
               for value in reference]
    position = settings.get("position", "outside_top")
    placements = {
        "outside_top": {"loc": "lower center", "bbox_to_anchor": (0.5, 1.02)},
        "outside_right": {"loc": "center left", "bbox_to_anchor": (1.02, 0.5)},
    }
    placement = placements.get(position, {"loc": position})
    font_size = settings.get("font_size") or cfg["style"]["font_size"]
    legend = ax.legend(handles, [format(v, settings.get("format", ".3g")) for v in reference],
                       title=settings.get("title") or cfg["columns"]["size"], fontsize=font_size,
                       frameon=False, borderaxespad=settings.get("pad", 0) / font_size,
                       ncol=min(3, len(reference)) if position == "outside_top" else 1,
                       handletextpad=1.1, columnspacing=1.8, **placement)
    ax._mcm_size_legend = legend


def _scatter(df, cfg, ax, is_bubble):
    c, d = cfg["columns"], cfg["display"]
    xy = numeric(df, [c["x"], c["y"]])
    need(not (c.get("group") and c.get("color")), "group 与连续数值 color 不能同时使用。")
    sizes = None
    areas = np.full(len(df), d["points"].get("area", 30))
    if is_bubble:
        sizes = numeric(df, c["size"])[:, 0]
        need(np.all(sizes > 0), "气泡大小列必须全部大于零，保证每个观测可见。")
        areas = sizes / sizes.max() * d["bubble"]["max_area"]
    if c.get("group"):
        groups = categories(df, c["group"])
        for i, (label, _) in enumerate(ordered_groups(df, c["group"])):
            take = groups == label
            style = point_style(cfg, i)
            style["s"] = areas[take]
            ax.scatter(xy[take, 0], xy[take, 1], label=label, **style)
    else:
        style = point_style(cfg, 0)
        style["s"] = areas
        if c.get("color"):
            values = numeric(df, c["color"])[:, 0]
            style.pop("color", None)
            image = ax.scatter(xy[:, 0], xy[:, 1], c=values, cmap=get_colormap(cfg),
                               norm=_normalization(values, cfg), **style)
            ax._mcm_mappable, ax._mcm_colorbar_label = image, c["color"]
        else:
            ax.scatter(xy[:, 0], xy[:, 1], **style)
    _id_annotations(ax, df, xy, cfg)
    identity = d.get("identity_line", {})
    if identity.get("enabled", False):
        # 仅当两个轴表示同一种量、同单位时才可解释为数值相等。
        lo, hi = float(xy.min()), float(xy.max())
        span = hi - lo if hi > lo else max(1.0, abs(lo))
        limits = [lo - 0.05 * span, hi + 0.05 * span]
        style = {key: identity[key] for key in ("color", "linestyle", "linewidth", "label")}
        artist, = ax.plot(limits, limits, **style)
        artist.set_gid("identity-line")
        ax.set(xlim=limits, ylim=limits, aspect="equal")
        # 后续统一坐标层应保持等值比较的相同单位长度。
        d["axes"]["equal"] = True
    if is_bubble:
        _bubble_legend(ax, sizes, d["bubble"]["max_area"], cfg)


def scatter(df, cfg, ax):
    _scatter(df, cfg, ax, False)


def bubble(df, cfg, ax):
    _scatter(df, cfg, ax, True)


def _category_ticks(ax, positions, labels, horizontal=False):
    (ax.set_yticks if horizontal else ax.set_xticks)(positions, labels)


def _zero_baseline(ax, values, horizontal=False):
    low, high = min(0, float(np.min(values))), max(0, float(np.max(values)))
    span = high - low or 1.0
    limits = (low - 0.06 * span if low < 0 else 0, high + 0.13 * span if high > 0 else 0)
    if low == high == 0:
        limits = (0, 1)
    (ax.set_xlim if horizontal else ax.set_ylim)(limits)


def _bar_style(cfg, index, key):
    b = cfg["display"]["bar"]
    override = cfg["display"].get("series", {}).get(key, {})
    return {"color": series_color(cfg, index, key), "alpha": override.get("alpha", 1),
            "edgecolor": b["edgecolor"], "linewidth": b["edgewidth"], "zorder": 3}


def bar(df, cfg, ax):
    c, d = cfg["columns"], cfg["display"]["bar"]
    labels = _unique_categories(df, c["category"])
    values = numeric(df, c["value"])[:, 0]
    positions, horizontal = np.arange(len(df)), d["horizontal"]
    ax._mcm_horizontal = horizontal
    params = _bar_style(cfg, 0, c["value"])
    if horizontal:
        bars = ax.barh(positions, values, height=d["width"], **params)
        ax.invert_yaxis()
    else:
        bars = ax.bar(positions, values, width=d["width"], **params)
    _category_ticks(ax, positions, labels, horizontal)
    _zero_baseline(ax, values, horizontal)
    _bar_labels(ax, bars, values, cfg)


def grouped_bar(df, cfg, ax):
    c, d = cfg["columns"], cfg["display"]["bar"]
    _nonempty_series(c["ys"])
    labels, values = _unique_categories(df, c["category"]), numeric(df, c["ys"])
    positions = np.arange(len(df))
    width, horizontal = d["group_width"] / values.shape[1], d["horizontal"]
    hatches = ["", "//", "..", "\\\\", "xx", "++"]
    ax._mcm_horizontal = horizontal
    for i, label in enumerate(_series_labels(cfg, c["ys"])):
        shift = positions + (i - (values.shape[1] - 1) / 2) * width
        params = _bar_style(cfg, i, c["ys"][i])
        params.update(hatch=hatches[i % len(hatches)] if d["hatches"] else None, label=label)
        actual_width = width * (1 - d["gap"])
        if horizontal:
            bars = ax.barh(shift, values[:, i], height=actual_width, **params)
        else:
            bars = ax.bar(shift, values[:, i], width=actual_width, **params)
        _bar_labels(ax, bars, values[:, i], cfg)
    if horizontal:
        ax.invert_yaxis()
    _category_ticks(ax, positions, labels, horizontal)
    _zero_baseline(ax, values, horizontal)


def stacked_bar(df, cfg, ax):
    c, d, options = cfg["columns"], cfg["display"]["bar"], _options(cfg)
    _nonempty_series(c["ys"])
    labels, values = _unique_categories(df, c["category"]), numeric(df, c["ys"])
    need(np.all(values >= 0), "堆叠图只接受非负且可相加的组成。")
    if options.get("normalize", False):
        totals = values.sum(axis=1)
        need(np.all(totals > 0), "百分比堆叠每行总和必须大于零。")
        values = values / totals[:, None] * 100
    positions, bottom, horizontal = np.arange(len(df)), np.zeros(len(df)), d["horizontal"]
    ax._mcm_horizontal = horizontal
    for i, label in enumerate(_series_labels(cfg, c["ys"])):
        params = _bar_style(cfg, i, c["ys"][i])
        params["label"] = label
        if horizontal:
            bars = ax.barh(positions, values[:, i], left=bottom, height=d["width"], **params)
        else:
            bars = ax.bar(positions, values[:, i], bottom=bottom, width=d["width"], **params)
        _bar_labels(ax, bars, values[:, i], cfg, center=True)
        bottom += values[:, i]
    if horizontal:
        ax.invert_yaxis()
    _category_ticks(ax, positions, labels, horizontal)
    upper = 100 if options.get("normalize", False) else max(1, float(bottom.max())) * 1.12
    if d.get("total_labels", False):
        a, delta, text = _annotation_style(cfg)
        for position, value in zip(positions, bottom):
            ax.annotate(format(float(value), a.get("format", ".1f")),
                        xy=(value, position) if horizontal else (position, value),
                        xytext=delta, textcoords="offset points",
                        ha="left" if horizontal else "center", va="center" if horizontal else "bottom",
                        annotation_clip=False, clip_on=False, **text)
    (ax.set_xlim if horizontal else ax.set_ylim)(0, upper)


def histogram(df, cfg, ax):
    c, options, d = cfg["columns"], _options(cfg), cfg["display"]["histogram"]
    values = numeric(df, c["value"])[:, 0]
    bins = options.get("bins", "auto")
    if isinstance(bins, (list, tuple, np.ndarray)):
        edges = np.asarray(bins, dtype=float)
        need(edges.ndim == 1 and len(edges) >= 2 and np.isfinite(edges).all()
             and np.all(np.diff(edges) > 0), "分箱边界必须是严格递增的有限数值列表。")
        need(edges[0] <= values.min() and edges[-1] >= values.max(), "分箱边界必须覆盖全部样本。")
    else:
        need(not isinstance(bins, bool), "bins不能是布尔值。")
        if isinstance(bins, (int, float)):
            need(float(bins).is_integer() and bins > 0, "bins箱数必须为正整数。")
            bins = int(bins)
        edges = np.histogram_bin_edges(values, bins=bins)
    groups = ordered_groups(df, c["group"]) if c.get("group") else [(None, df)]
    for i, (label, group) in enumerate(groups):
        edgecolor = d["edgecolor"]
        if edgecolor == "auto":
            edgecolor = series_color(cfg, i) if d["style"] == "step" else "white"
        ax.hist(numeric(group, c["value"])[:, 0], bins=edges,
                density=options.get("density", False), histtype="step" if d["style"] == "step" else "bar",
                color=series_color(cfg, i), alpha=d["alpha"], edgecolor=edgecolor,
                linewidth=d["linewidth"], label=label)


def _group_samples(df, cfg):
    groups = ordered_groups(df, cfg["columns"]["group"])
    return [str(name) for name, _ in groups], [numeric(part, cfg["columns"]["value"])[:, 0] for _, part in groups]


def _jittered_points(ax, arrays, cfg):
    d = cfg["display"]["sample_points"]
    if not d["enabled"]:
        return
    rng = np.random.default_rng(d["seed"])
    for i, values in enumerate(arrays):
        # 只移动横向显示位置，原始观测值和样本数量完全保留。
        ax.scatter(i + 1 + rng.uniform(-d["jitter"], d["jitter"], len(values)), values,
                   s=d["area"], marker=d["marker"], alpha=d["alpha"],
                   color=series_color(cfg, i), edgecolors="none", zorder=3)


def box(df, cfg, ax):
    d, samples = cfg["display"]["box"], cfg["display"]["sample_points"]
    labels, arrays = _group_samples(df, cfg)
    need(all(len(v) >= 2 for v in arrays), "箱线图每组至少需要两个样本。")
    artists = ax.boxplot(arrays, tick_labels=labels, patch_artist=True,
                         widths=d["width"], whis=1.5, showfliers=not samples["enabled"],
                         medianprops={"color": d["median_color"], "linewidth": d["median_width"]},
                         boxprops={"color": d["edgecolor"], "linewidth": d["linewidth"]},
                         whiskerprops={"color": d["whisker_color"], "linewidth": d["whisker_width"]},
                         capprops={"color": d["cap_color"], "linewidth": d["cap_width"]})
    for i, patch in enumerate(artists["boxes"]):
        patch.set_facecolor(series_color(cfg, i))
        patch.set_alpha(d["alpha"])
    _jittered_points(ax, arrays, cfg)


def violin(df, cfg, ax):
    d = cfg["display"]["violin"]
    labels, arrays = _group_samples(df, cfg)
    need(all(len(v) >= 3 and np.ptp(v) > 0 for v in arrays), "小提琴每组至少3个且不能全部相同的样本。")
    artists = ax.violinplot(arrays, showmeans=d["mean"], showmedians=d["median"],
                            showextrema=d["extrema"], widths=d["width"])
    for i, body in enumerate(artists["bodies"]):
        body.set_facecolor(series_color(cfg, i))
        body.set_edgecolor(series_color(cfg, i) if d["edgecolor"] == "auto" else d["edgecolor"])
        body.set_linewidth(d["edgewidth"])
        body.set_alpha(d["alpha"])
    for key in ("cmedians", "cmeans", "cbars", "cmins", "cmaxes"):
        if key in artists:
            artists[key].set_color("#444444" if d["edgecolor"] == "auto" else d["edgecolor"])
    ax.set_xticks(np.arange(1, len(labels) + 1), labels)
    _jittered_points(ax, arrays, cfg)


def _heatmap_matrix(ax, values, row_labels, col_labels, cfg, correlation_mode=False):
    d = cfg["display"]["heatmap"]
    norm = _normalization(values, cfg)
    if correlation_mode:
        need(norm.vmin == -1 and norm.vmax == 1, "相关矩阵颜色范围固定为[-1,1]。")
    mask = np.zeros(values.shape, dtype=bool)
    if correlation_mode:
        matrix = cfg["display"]["matrix"]
        if matrix["triangle"] == "upper":
            mask |= np.tril(np.ones_like(mask), -1)
        elif matrix["triangle"] == "lower":
            mask |= np.triu(np.ones_like(mask), 1)
        if not matrix["diagonal"]:
            np.fill_diagonal(mask, True)
    image = ax.pcolormesh(np.ma.array(values, mask=mask), cmap=get_colormap(cfg), norm=norm,
                         edgecolors=d["edgecolor"] if d["edges"] else "none",
                         linewidth=d["edgewidth"] if d["edges"] else 0)
    ax.set_xticks(np.arange(len(col_labels)) + 0.5, col_labels)
    ax.set_yticks(np.arange(len(row_labels)) + 0.5, row_labels)
    ax.set_ylim(len(row_labels), 0)
    ax.set_xlim(0, len(col_labels))
    ax.set_aspect("equal" if d["square"] else "auto")
    ax._mcm_mappable, ax._mcm_colorbar_label = image, "Pearson r" if correlation_mode else "Value"
    if d["annotate"]:
        for row in range(values.shape[0]):
            for col in range(values.shape[1]):
                if mask[row, col]:
                    continue
                color = d["text_color"]
                if color == "auto":
                    rgba = image.cmap(image.norm(values[row, col]))
                    luminance = np.dot(np.array(mcolors.to_rgb(rgba)), [0.2126, 0.7152, 0.0722])
                    color = "black" if luminance > 0.48 else "white"
                ax.text(col + 0.5, row + 0.5, format(float(values[row, col]), d["format"]),
                        ha="center", va="center", color=color,
                        fontsize=d.get("font_size") or cfg["style"]["font_size"])


def heatmap(df, cfg, ax):
    c = cfg["columns"]
    _nonempty_series(c["ys"])
    _heatmap_matrix(ax, numeric(df, c["ys"]), _unique_categories(df, c["row"]),
                    _series_labels(cfg, c["ys"]), cfg)


def correlation(df, cfg, ax):
    c = cfg["columns"]
    _nonempty_series(c["ys"])
    need(len(c["ys"]) >= 2, "相关矩阵至少需要两列变量。")
    values = numeric(df, c["ys"])
    need(len(values) >= 3, "相关矩阵至少需要3行观测。")
    need(not (np.ptp(values, axis=0) == 0).any(), "常数列的Pearson相关系数未定义。")
    matrix = np.corrcoef(values, rowvar=False)
    need(np.isfinite(matrix).all(), "相关系数得到无效值，请检查数据尺度。")
    labels = _series_labels(cfg, c["ys"])
    _heatmap_matrix(ax, matrix, labels, labels, cfg, True)


def errorbar(df, cfg, ax):
    c, d, options = cfg["columns"], cfg["display"], _options(cfg)
    interval_label = options.get("interval_label", "")
    need(isinstance(interval_label, str) and interval_label.strip(), "区间点必须填写 options.interval_label。")
    labels = _unique_categories(df, c["category"])
    central, lower, upper = numeric(df, [c["value"], c["lower"], c["upper"]]).T
    need(np.all((lower <= central) & (central <= upper)), "区间须满足 lower <= value <= upper。")
    interval = d["interval"]
    need(interval["enabled"] or d["points"]["enabled"], "中心点和区间不能同时关闭。")
    positions = np.arange(len(df))
    point = point_style(cfg, 0)
    style = {"linestyle": "None", "marker": point["marker"] if d["points"]["enabled"] else None,
             "markersize": np.sqrt(point["s"]), "color": point["color"],
             "alpha": point["alpha"], "markeredgecolor": point["edgecolors"],
             "markeredgewidth": point["linewidths"]}
    ax.errorbar(positions, central,
                yerr=np.vstack([central - lower, upper - central]) if interval["enabled"] else None,
                ecolor=series_color(cfg, 0) if interval["color"] == "auto" else interval["color"], elinewidth=interval["linewidth"],
                capsize=interval["capsize"], capthick=interval["capthick"], label=interval_label, **style)
    _category_ticks(ax, positions, labels)
    ax.margins(x=0.15, y=0.12)
    a, delta, text = _annotation_style(cfg)
    if a.get("enabled", False):
        for position, value in zip(positions, central):
            ax.annotate(format(float(value), a.get("format", ".1f")), xy=(position, value),
                        xytext=delta, textcoords="offset points", ha="center", va="bottom", **text)


BASIC = {"line": line, "band": band, "scatter": scatter, "bubble": bubble,
         "bar": bar, "grouped_bar": grouped_bar, "stacked_bar": stacked_bar,
         "histogram": histogram, "box": box, "violin": violin,
         "heatmap": heatmap, "correlation": correlation, "errorbar": errorbar}
