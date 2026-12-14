"""生成教学用模拟数据和26份配置；默认保留一切已有文件。

运行：python build_examples.py
只有确认要重建示例时才运行：python build_examples.py --overwrite
所有数值均为模拟值，不是任何真实研究或比赛结果。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent


def example_tables() -> dict[str, pd.DataFrame]:
    """使用固定随机种子，生成不同图型需要的宽表、长表、网格和边表。"""
    rng = np.random.default_rng(20261114)
    time = np.arange(13)
    trend = 20 + 2 * time + 3 * np.sin(time / 2)
    tables = {
        "timeseries": pd.DataFrame({"Time": time, "Model_A": trend,
                                    "Model_B": 18 + 2.4 * time}),
        "band": pd.DataFrame({"Time": time, "Prediction": trend,
                              "Lower": trend - (2 + time / 5),
                              "Upper": trend + (2 + time / 5)}),
        "comparison": pd.DataFrame({"Scenario": ["S1", "S2", "S3", "S4", "S5"],
                                    "Model_A": [480, 520, 450, 570, 600],
                                    "Model_B": [430, 470, 420, 510, 540],
                                    "Model_C": [410, 490, 440, 500, 520]}),
        "composition": pd.DataFrame({"Scenario": ["S1", "S2", "S3", "S4"],
                                     "Labor": [30, 25, 35, 28],
                                     "Transport": [20, 30, 18, 25],
                                     "Equipment": [50, 45, 47, 47]}),
        "intervals": pd.DataFrame({"Model": ["Model A", "Model B", "Model C"],
                                   "Estimate": [75, 81, 85],
                                   "Lower": [70, 77, 82], "Upper": [80, 85, 88]}),
        "sensitivity": pd.DataFrame({"Parameter": ["Demand", "Capacity", "Price", "Delay", "Efficiency"],
                                     "Low": [85, 110, 92, 97, 107],
                                     "High": [117, 91, 109, 105, 93]}),
        "radar": pd.DataFrame({"Metric": ["Accuracy", "Speed", "Stability", "Coverage", "Efficiency"],
                               "Model_A": [0.85, 0.60, 0.78, 0.72, 0.66],
                               "Model_B": [0.76, 0.88, 0.70, 0.81, 0.84]}),
        "edges": pd.DataFrame({"Source": ["A", "A", "B", "B", "C", "C", "D", "E", "F", "G", "G", "H"],
                               "Target": ["B", "C", "D", "E", "E", "F", "G", "G", "H", "H", "I", "I"],
                               "Weight": [2, 3, 2, 1, 4, 2, 3, 2, 1, 2, 3, 2]}),
        "shares": pd.DataFrame({"Category": ["Residential", "Industry", "Transport", "Other"],
                                "Value": [38, 29, 23, 10]}),
    }
    groups = np.repeat(["Group A", "Group B", "Group C"], 40)
    values = np.concatenate([rng.normal(0, 0.8, 40), rng.normal(0.5, 0.9, 40),
                             rng.normal(1.0, 0.7, 40)])
    tables["samples"] = pd.DataFrame({"Group": groups, "Value": values})
    x = rng.uniform(0, 10, 60)
    tables["scatter"] = pd.DataFrame({"X": x, "Y": 1.7 * x + rng.normal(0, 2, 60),
                                      "Group": np.repeat(["Region A", "Region B"], 30)})
    tables["bubble"] = pd.DataFrame({"Income": rng.uniform(20, 70, 24),
                                     "Access": rng.uniform(35, 95, 24),
                                     "Population": rng.uniform(10, 100, 24),
                                     "Intensity": rng.uniform(0.2, 0.9, 24)})
    latent = rng.normal(0, 1, 90)
    tables["correlation"] = pd.DataFrame({"Demand": latent + rng.normal(0, .3, 90),
                                          "Cost": .7 * latent + rng.normal(0, .5, 90),
                                          "Capacity": rng.normal(0, 1, 90),
                                          "Delay": -.6 * latent + rng.normal(0, .6, 90)})
    actual = rng.uniform(10, 100, 80)
    predicted = actual + rng.normal(0, 5, 80)
    tables["predictions"] = pd.DataFrame({"Actual": actual, "Predicted": predicted,
                                          "Residual": predicted - actual})
    cost = rng.uniform(20, 100, 60)
    tables["pareto"] = pd.DataFrame({"Cost": cost,
                                     "Emission": 120 - .7 * cost + rng.uniform(0, 25, 60)})
    iteration = np.arange(1, 81)
    tables["convergence"] = pd.DataFrame({"Iteration": iteration,
                                          "Algorithm_A": 12 + 35 * np.exp(-iteration / 12),
                                          "Algorithm_B": 10 + 42 * np.exp(-iteration / 20)})
    gx, gy = np.meshgrid(np.linspace(-3, 3, 21), np.linspace(-3, 3, 21))
    tables["grid"] = pd.DataFrame({"X": gx.ravel(), "Y": gy.ravel(),
                                   "Z": ((gx - .5) ** 2 + .7 * (gy + .3) ** 2).ravel()})
    sx, sy = rng.uniform(0, 100, 45), rng.uniform(0, 80, 45)
    tables["spatial"] = pd.DataFrame({"East_km": sx, "North_km": sy,
                                      "Demand": 20 + 50 * np.exp(-((sx-50)**2 + (sy-40)**2)/1000)})
    return {name: frame.round(6) for name, frame in tables.items()}


def example_configs() -> list[tuple[str, dict]]:
    """每份配置完整声明数据路径、列映射、标签和输出文件名。"""
    result = []

    def add(kind, table, columns, x="", y="", options=None, style=None):
        name = f"{len(result) + 1:02d}_{kind}"
        cfg = {"kind": kind, "input": f"../data/{table}.csv", "sheet": table,
               "columns": columns, "options": options or {},
               "labels": {"x": x, "y": y}, "output": f"../figures/{name}"}
        if style:
            cfg["style"] = style
        result.append((name, cfg))

    add("line", "timeseries", {"x": "Time", "ys": ["Model_A", "Model_B"]},
        "Time (day)", "Output (unit)", {"series_labels": ["Model A", "Model B"], "sort": True, "markers": True})
    add("band", "band", {"x": "Time", "y": "Prediction", "lower": "Lower", "upper": "Upper"},
        "Time (day)", "Output (unit)", {"series_label": "Prediction", "interval_label": "Illustrative interval"})
    add("scatter", "scatter", {"x": "X", "y": "Y", "group": "Group"}, "Input (unit)", "Response (unit)")
    add("bubble", "bubble", {"x": "Income", "y": "Access", "size": "Population", "color": "Intensity"},
        "Income (thousand USD)", "Access (%)", {"size_label": "Population (thousand)", "colorbar_label": "Intensity"},
        {"height_cm": 12})
    add("bar", "comparison", {"category": "Scenario", "value": "Model_A"}, "Scenario", "Cost (CNY)")
    add("grouped_bar", "comparison", {"category": "Scenario", "ys": ["Model_A", "Model_B", "Model_C"]},
        "Scenario", "Cost (CNY)", {"series_labels": ["Model A", "Model B", "Model C"]})
    add("stacked_bar", "composition", {"category": "Scenario", "ys": ["Labor", "Transport", "Equipment"]},
        "Scenario", "Share (%)", {"normalize": True, "series_labels": ["Labor", "Transport", "Equipment"]})
    add("histogram", "samples", {"value": "Value", "group": "Group"}, "Error (unit)", "Count", {"bins": 12})
    add("box", "samples", {"group": "Group", "value": "Value"}, "Group", "Error (unit)", {"points": True})
    add("violin", "samples", {"group": "Group", "value": "Value"}, "Group", "Error (unit)", {"points": True})
    add("heatmap", "comparison", {"row": "Scenario", "ys": ["Model_A", "Model_B", "Model_C"]}, "Model", "Scenario",
        {"series_labels": ["Model A", "Model B", "Model C"], "annotate": True, "fmt": ".0f", "vmin": 400,
         "vmax": 650, "colorbar_label": "Cost (CNY)"}, {"height_cm": 12})
    add("correlation", "correlation", {"ys": ["Demand", "Cost", "Capacity", "Delay"]}, "", "",
        {"annotate": True, "fmt": ".2f"}, {"height_cm": 14, "font_size": 10})
    add("errorbar", "intervals", {"category": "Model", "value": "Estimate", "lower": "Lower", "upper": "Upper"},
        "Model", "Score (point)", {"interval_label": "Illustrative 95% CI"})
    add("prediction", "predictions", {"actual": "Actual", "predicted": "Predicted"},
        "Observed (unit)", "Predicted (unit)", {"identity": True})
    add("residual", "predictions", {"predicted": "Predicted", "residual": "Residual"},
        "Predicted (unit)", "Residual (unit)", {"residual_definition": "predicted - actual"})
    add("qq", "predictions", {"value": "Residual"}, "Theoretical normal quantile", "Ordered residual (unit)")
    add("ecdf", "samples", {"value": "Value", "group": "Group"}, "Error (unit)", "Cumulative probability")
    add("tornado", "sensitivity", {"parameter": "Parameter", "low": "Low", "high": "High"},
        "Change from baseline (unit)", "Parameter", {"baseline": 100}, {"height_cm": 12})
    add("radar", "radar", {"metric": "Metric", "ys": ["Model_A", "Model_B"]}, "", "",
        {"series_labels": ["Model A", "Model B"]}, {"height_cm": 14})
    add("pareto", "pareto", {"x": "Cost", "y": "Emission"}, "Cost (unit)", "Emission (unit)",
        {"minimize": [True, True]})
    add("convergence", "convergence", {"x": "Iteration", "ys": ["Algorithm_A", "Algorithm_B"]},
        "Iteration", "Objective value", {"series_labels": ["Algorithm A", "Algorithm B"]})
    add("contour", "grid", {"x": "X", "y": "Y", "z": "Z"}, "Parameter x", "Parameter y",
        {"levels": 12, "cmap": "viridis", "z_label": "Objective value"}, {"height_cm": 12})
    add("surface", "grid", {"x": "X", "y": "Y", "z": "Z"}, "Parameter x", "Parameter y",
        {"cmap": "viridis", "z_label": "Objective value"}, {"height_cm": 12})
    add("network", "edges", {"source": "Source", "target": "Target", "weight": "Weight"}, "", "",
        {"directed": False, "seed": 42}, {"height_cm": 12})
    add("spatial", "spatial", {"x": "East_km", "y": "North_km", "value": "Demand"},
        "Easting (km)", "Northing (km)", {"color_label": "Demand (unit)"}, {"height_cm": 12})
    add("donut", "shares", {"category": "Category", "value": "Value"}, "", "", {}, {"height_cm": 12})
    from mcmplots.templates import with_display_controls
    return [(name, with_display_controls(cfg)) for name, cfg in result]


def build(overwrite=False):
    tables = example_tables()
    for folder in ("data", "configs", "figures"):
        (ROOT / folder).mkdir(exist_ok=True)
    written = 0
    for name, frame in tables.items():
        path = ROOT / "data" / f"{name}.csv"
        if overwrite or not path.exists():
            frame.to_csv(path, index=False, encoding="utf-8-sig")
            written += 1
    workbook = ROOT / "data" / "sample_data.xlsx"
    if overwrite or not workbook.exists():
        with pd.ExcelWriter(workbook, engine="openpyxl") as writer:
            for name, frame in tables.items():
                frame.to_excel(writer, sheet_name=name, index=False)
        written += 1
    for name, cfg in example_configs():
        path = ROOT / "configs" / f"{name}.json"
        if overwrite or not path.exists():
            path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            written += 1
    print(f"写入 {written} 个文件；已有文件{'已按 --overwrite 重建' if overwrite else '均保留'}。")
    print("示例中的全部数值均为模拟数据，只供学习绘图。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--overwrite", action="store_true", help="明确覆盖本脚本管理的示例数据和配置；慎用")
    args = parser.parse_args()
    build(args.overwrite)
