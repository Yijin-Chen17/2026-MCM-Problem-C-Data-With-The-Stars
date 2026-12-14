"""公用的数据校验；不填补缺失值，不无声删除观测。"""
from __future__ import annotations

import numpy as np
import pandas as pd

COLORS = ["#0072B2", "#D55E00", "#009E73", "#CC79A7",
          "#E69F00", "#56B4E9", "#332288", "#666666"]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def require_columns(df, names):
    names = [names] if isinstance(names, str) else list(names)
    need(bool(names), "至少指定一列数据。")
    need(all(isinstance(n, str) for n in names), "columns 中必须填写列名字符串。")
    absent = [n for n in names if n not in df.columns]
    need(not absent, f"缺少列 {absent}；实际列为 {list(df.columns)}")


def numeric(df, names):
    """数值列转为二维浮点数组；报出非法值对应的表格行号。"""
    names = [names] if isinstance(names, str) else list(names)
    require_columns(df, names)
    need(len(df) > 0, "输入表格没有数据行。")
    arrays = []
    for name in names:
        series = df[name]
        need(not pd.api.types.is_bool_dtype(series), f"列 {name} 不能是布尔类型。")
        converted = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
        invalid = ~np.isfinite(converted)
        rows = (np.flatnonzero(invalid)[:8] + 2).tolist()
        need(not invalid.any(), f"列 {name} 含缺失、非数值或无穷值；表格行号示例 {rows}。请先处理数据。")
        arrays.append(converted)
    return np.column_stack(arrays)


def categories(df, name):
    require_columns(df, name)
    need(len(df) > 0, "输入表格没有数据行。")
    series = df[name]
    need(not series.isna().any(), f"类别列 {name} 含缺失值。")
    text = series.astype(str).to_numpy()
    need(all(s.strip() for s in text), f"类别列 {name} 含空白字符串。")
    return text


def ordered_groups(df, col):
    labels = categories(df, col)
    return [(label, df.loc[labels == label]) for label in dict.fromkeys(labels)]


def palette(cfg):
    colors = cfg.get("display", {}).get("colors", cfg.get("style", {}).get("colors", COLORS))
    need(isinstance(colors, list) and len(colors) > 0, "display.colors 必须是非空颜色列表。")
    return colors
