"""配置、导入和导出入口；绘图本身位于 basic.py 与 models.py。"""
from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import os
import platform
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import is_color_like
import numpy as np
import pandas as pd

from .basic import BASIC
from .models import MODELS
from .common import need
from .display import resolve_display, apply_display
from .display_schema import validate_legacy
from . import __version__

ROOT = Path(__file__).resolve().parents[1]
PLOTS = {**BASIC, **MODELS}
STYLE_KEYS = {"width_cm", "height_cm", "font_size", "font_family", "line_width",
              "marker_size", "dpi", "formats", "colors", "background", "transparent",
              "title_enabled", "title_size"}
CONFIG_KEYS = {"kind", "input", "sheet", "columns", "options", "labels", "output", "style", "display"}


def read_json(path):
    try:
        value = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"JSON 语法错误：{path}，第{exc.lineno}行第{exc.colno}列；不能写注释或尾逗号。") from exc
    need(isinstance(value, dict), f"{path} 顶层必须是 JSON 对象。")
    return value


def read_table(path, sheet=0):
    """首行为列名；先检查重复列名，再交给 pandas 读取。"""
    path = Path(path)
    need(path.is_file(), f"找不到数据文件：{path}")
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.reader(handle)
            headers = next(reader, [])
            for line_number, row in enumerate(reader, start=2):
                if row:
                    need(len(row) == len(headers), f"CSV 第{line_number}行的单元格数量与列名不一致。数字内部不能直接用逗号分隔。")
        loader = lambda: pd.read_csv(path, encoding="utf-8-sig")
    elif path.suffix.lower() == ".xlsx":
        need(isinstance(sheet, (str, int)) and not isinstance(sheet, bool), "sheet 填工作表名称或从0开始的整数。")
        head = pd.read_excel(path, sheet_name=sheet, header=None, nrows=1, engine="openpyxl")
        headers = head.iloc[0].tolist() if len(head) else []
        loader = lambda: pd.read_excel(path, sheet_name=sheet, engine="openpyxl")
    else:
        raise ValueError("只支持 .csv 和 .xlsx；旧版 .xls 请另存为 .xlsx。")
    need(headers and all(pd.notna(h) and str(h).strip() for h in headers), "首行必须是非空列名；数据区不能有总标题或空列。")
    names = [str(h) for h in headers]
    need(len(names) == len(set(names)), "存在重复列名；请在原表中重命名，避免 pandas 自动改名。")
    df = loader()
    df.columns = names
    need(len(df) > 0, "输入表格只有列名，没有观测数据。")
    return df


def load_config(path, formats=None):
    path = Path(path).expanduser().resolve()
    cfg = read_json(path)
    need(not (set(cfg) - CONFIG_KEYS), f"未知配置项：{set(cfg) - CONFIG_KEYS}")
    for key in ["kind", "input", "columns", "output"]:
        need(key in cfg, f"缺少配置项：{key}")
    need(cfg["kind"] in PLOTS, f"未知 kind：{cfg['kind']}，运行 python run.py --list 查看。")
    for key in ["input", "output"]:
        need(isinstance(cfg[key], str) and cfg[key].strip(), f"{key} 必须是非空路径字符串。")
    need(isinstance(cfg["columns"], dict) and cfg["columns"], "columns 必须是非空对象。")
    for key in ["options", "style", "labels", "display"]:
        need(isinstance(cfg.get(key, {}), dict), f"{key} 必须是对象。")
    validate_legacy(cfg)
    style = read_json(ROOT / "settings.json")
    style.update(cfg.get("style", {}))
    need(not (set(style) - STYLE_KEYS), f"未知样式参数：{set(style) - STYLE_KEYS}")
    if formats:
        style["formats"] = list(formats)
    style.setdefault("background", "white")
    style.setdefault("transparent", False)
    style.setdefault("title_enabled", False)
    style.setdefault("title_size", style["font_size"])
    for key in ["width_cm", "height_cm", "font_size", "title_size", "dpi"]:
        value = style.get(key)
        need(isinstance(value, (int, float)) and not isinstance(value, bool) and np.isfinite(value) and value > 0,
             f"style.{key} 必须是正数。")
    need(style["font_size"] >= 5, "字体不得小于5pt；推荐按最终插图尺寸使用10–12pt。")
    need(style["title_size"] >= 5, "标题字号不得小于5pt。")
    need(isinstance(style["formats"], list) and style["formats"] and
         all(s in {"pdf", "svg", "png"} for s in style["formats"]), "formats 只支持非空的 pdf/svg/png 列表。")
    style["formats"] = list(dict.fromkeys(style["formats"]))
    fonts = style.get("font_family")
    need(isinstance(fonts, list) and fonts and all(isinstance(f, str) for f in fonts), "font_family 是字体名称列表。")
    need(is_color_like(style["background"]), "background 必须是有效颜色。")
    for key in ["transparent", "title_enabled"]:
        need(isinstance(style[key], bool), f"style.{key} 必须是 true/false。")
    for key in ["line_width", "marker_size"]:
        if key in style:
            need(isinstance(style[key], (int,float)) and not isinstance(style[key],bool)
                 and np.isfinite(style[key]) and style[key] > 0, f"旧样式 {key} 必须是有限正数。")
    if "colors" in style:
        need(isinstance(style["colors"],list) and style["colors"] and all(is_color_like(c) for c in style["colors"]), "colors 必须是有效颜色列表。")
    cfg["style"] = style
    cfg.setdefault("options", {})
    cfg.setdefault("labels", {})
    cfg["_display_explicit"] = deepcopy(cfg.get("display", {}))
    cfg["display"] = resolve_display(cfg)
    input_path = (path.parent / Path(cfg["input"]).expanduser()).resolve()
    output_path = (path.parent / Path(cfg["output"]).expanduser()).resolve()
    need(output_path.suffix.lower() not in {".png", ".svg", ".pdf", ".json"}, "output 填文件名主干，不加扩展名。")
    return cfg, input_path, output_path


def apply_style(style):
    installed = {f.name for f in font_manager.fontManager.ttflist}
    fonts = [f for f in style["font_family"] if f in installed]
    if not fonts:
        fonts = ["DejaVu Serif"]
    mpl.rcParams.update({
        "font.family": fonts, "font.size": style["font_size"],
        "axes.labelsize": style["font_size"], "xtick.labelsize": style["font_size"],
        "ytick.labelsize": style["font_size"], "legend.fontsize": style["font_size"],
        "axes.titlesize": style["title_size"], "axes.linewidth": 0.8,
        "lines.linewidth": 1.2, "lines.markersize": 5,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.unicode_minus": True, "pdf.fonttype": 42, "ps.fonttype": 42,
        "svg.fonttype": "none", "text.usetex": False,
        "figure.facecolor": style["background"], "axes.facecolor": style["background"],
        "savefig.facecolor": style["background"], "savefig.bbox": None,
    })
    return fonts


def draw(df, cfg):
    style = cfg["style"]
    resolved_fonts = apply_style(style)
    kind = cfg["kind"]
    projection = {"radar": "polar", "surface": "3d"}.get(kind)
    fig = plt.figure(figsize=(style["width_cm"] / 2.54, style["height_cm"] / 2.54), layout="constrained")
    try:
        ax = fig.add_subplot(111, projection=projection)
        PLOTS[kind](df, cfg, ax)
        apply_display(fig, ax, cfg)
        fig.canvas.draw()
        return fig, resolved_fonts
    except Exception:
        plt.close(fig)
        raise


def make_plot(config_path, *, check=False, formats=None):
    """返回导出文件列表；check只在内存校验和排版，不写图形文件。"""
    config_path = Path(config_path).resolve()
    cfg, input_path, stem = load_config(config_path, formats)
    df = read_table(input_path, cfg.get("sheet", 0))
    fig, fonts = draw(df, cfg)
    try:
        if check:
            return []
        stem.parent.mkdir(parents=True, exist_ok=True)
        outputs = [Path(str(stem) + "." + fmt) for fmt in cfg["style"]["formats"]]
        metadata = {
            "library_version": __version__, "created_utc": datetime.now(timezone.utc).isoformat(),
            "config_file": str(config_path), "data_file": str(input_path),
            "data_sha256": hashlib.sha256(input_path.read_bytes()).hexdigest(),
            "sheet": cfg.get("sheet", 0), "rows_read": len(df), "rows_excluded": 0,
            "available_columns": list(df.columns), "resolved_fonts": fonts,
            "python": platform.python_version(),
            "packages": {name: importlib.metadata.version(name) for name in
                         ["numpy", "pandas", "matplotlib", "scipy", "openpyxl", "networkx"]},
            "config": deepcopy({key:value for key,value in cfg.items() if not key.startswith("_")}), "outputs": [p.name for p in outputs],
            "note": "示例数据为模拟数据。替换后请自行在图注记录真实数据来源及区间含义。",
        }
        # 固定物理页幅；不使用 bbox_inches='tight'，以免裁切改变导出宽度。
        with tempfile.TemporaryDirectory(prefix=".plot-export-", dir=stem.parent) as folder:
            temporary = Path(folder)
            for output in outputs:
                fig.savefig(temporary / output.name, dpi=cfg["style"]["dpi"], bbox_inches=None,
                            transparent=cfg["style"]["transparent"],
                            facecolor="none" if cfg["style"]["transparent"] else cfg["style"]["background"])
            meta_path = Path(str(stem) + ".metadata.json")
            (temporary / meta_path.name).write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            for output in outputs + [meta_path]:
                os.replace(temporary / output.name, output)
        return outputs
    finally:
        plt.close(fig)
