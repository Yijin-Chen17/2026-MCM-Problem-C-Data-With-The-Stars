"""示例配置升级：保留数据/标签/统计约定，只把显示控制集中到display。"""
from __future__ import annotations

from copy import deepcopy
from .display import resolve_display

KEEP_OPTIONS = {
    "line": {"sort", "x_datetime", "series_labels"},
    "band": {"sort", "x_datetime", "series_label", "interval_label"},
    "scatter": set(), "bubble": set(), "bar": set(),
    "grouped_bar": {"series_labels"}, "stacked_bar": {"series_labels", "normalize"},
    "histogram": {"bins", "density"}, "box": set(), "violin": set(),
    "heatmap": {"series_labels"}, "correlation": {"series_labels"},
    "errorbar": {"interval_label"}, "prediction": set(),
    "residual": {"residual_definition"}, "qq": set(), "ecdf": set(),
    "tornado": {"baseline", "low_label", "high_label"},
    "radar": {"series_labels"}, "pareto": {"minimize"},
    "convergence": {"series_labels", "log_y"}, "contour": {"levels", "z_label"},
    "surface": {"z_label"}, "network": {"directed", "seed"},
    "spatial": set(), "donut": set(),
}


def with_display_controls(config):
    """返回只含适用模块的配置；高级轴参数留给手册按需加入。"""
    cfg = deepcopy(config)
    cfg.setdefault("style", {})
    cfg["style"].setdefault("font_size", 12)
    resolved = resolve_display(cfg)
    display = {}
    for key, value in resolved.items():
        if key in {"axes", "series"}:
            continue
        if key == "reference_lines" and cfg["kind"] in {"bar", "grouped_bar", "stacked_bar"} and not any(value.values()):
            continue
        if key == "grid":
            display[key] = {axis: {"enabled": settings["enabled"]}
                            for axis, settings in value.items() if axis in {"horizontal", "vertical"}}
        elif key == "legend":
            display[key] = {k: value[k] for k in ["enabled", "position", "columns"] if k in value}
        elif key == "colorbar":
            display[key] = {k: value[k] for k in ["enabled", "label", "orientation", "position"] if k in value}
        elif key == "annotations":
            display[key] = {k: value[k] for k in ["enabled", "format"] if k in value}
        else:
            display[key] = deepcopy(value)
    # 常用配置不把继承的字号写死；基础字号改变时，这些元素随之变化。
    def inherited_fonts(value):
        if isinstance(value, dict):
            return {k: inherited_fonts(v) for k, v in value.items()
                    if k not in {"font_size", "label_size", "scale_label_size"}}
        if isinstance(value, list):
            return [inherited_fonts(v) for v in value]
        return value
    display = inherited_fonts(display)
    # 已有用户display全部保留；尤其是高级axes和series覆盖。
    original = cfg.get("display", {})
    def merge(left, right):
        for key, value in right.items():
            if isinstance(value, dict) and isinstance(left.get(key), dict):
                merge(left[key], value)
            else:
                left[key] = deepcopy(value)
    merge(display, original)
    if cfg["kind"] in {"line", "radar", "convergence"} and "series" not in original:
        styles, markers = ["-", "--", "-.", ":"], ["o", "s", "^", "D", "v", "P", "X", "<"]
        display["series"] = {
            column: {"linestyle": styles[i % len(styles)], "marker": markers[i % len(markers)]}
            for i, column in enumerate(cfg["columns"]["ys"])
        }
    cfg["display"] = display
    cfg["options"] = {k: v for k, v in cfg.get("options", {}).items()
                      if k in KEEP_OPTIONS[cfg["kind"]]}
    for key in ["colors", "line_width", "marker_size"]:
        cfg["style"].pop(key, None)
    if "font_size" not in config.get("style", {}):
        cfg["style"].pop("font_size", None)
    if not cfg["style"]:
        cfg.pop("style")
    if cfg["kind"] in {"network", "donut", "radar"}:
        cfg["labels"] = {k:v for k,v in cfg.get("labels", {}).items() if k not in {"x", "y"}}
    return cfg
