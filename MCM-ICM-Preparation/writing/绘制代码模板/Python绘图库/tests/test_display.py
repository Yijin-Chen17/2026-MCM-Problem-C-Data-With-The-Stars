"""验证配置的可观察效果与适用范围；运行 python -m unittest discover -s tests -v。"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from mcmplots.engine import load_config, read_table, draw, make_plot


def merge(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            merge(a[k], v)
        else:
            a[k] = deepcopy(v)
    return a


class DisplayTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.temp = Path(self.folder.name)

    def tearDown(self):
        plt.close("all")
        self.folder.cleanup()

    def config(self, kind, update=None):
        path = next((ROOT / "configs").glob(f"*_{kind}.json"))
        cfg = json.loads(path.read_text())
        cfg["input"] = str((path.parent / cfg["input"]).resolve())
        cfg["output"] = str(self.temp / kind)
        if update:
            merge(cfg, update)
        target = self.temp / f"{kind}.json"
        target.write_text(json.dumps(cfg))
        return target

    def render(self, kind, update=None, data=None):
        cfg, inp, _ = load_config(self.config(kind, update))
        df = read_table(inp, cfg.get("sheet", 0)) if data is None else data
        fig, _ = draw(df, cfg)
        return fig, fig.axes[0], cfg

    def test_all_26_inputs(self):
        for path in sorted((ROOT / "configs").glob("*.json")):
            with self.subTest(path=path.name):
                cfg, inp, _ = load_config(path)
                fig, _ = draw(read_table(inp, cfg.get("sheet", 0)), cfg)
                self.assertEqual(len(fig.axes) >= 1, True)
                plt.close(fig)

    def test_grid_final_switches(self):
        _, ax, _ = self.render("line", {"display": {"grid": {
            "horizontal": {"enabled": False}, "vertical": {"enabled": True}}}})
        self.assertFalse(any(g.get_visible() for g in ax.get_ygridlines()))
        self.assertTrue(any(g.get_visible() for g in ax.get_xgridlines()))

    def test_grid_does_not_leak_to_next_figure(self):
        self.render("line", {"display": {"grid": {"horizontal": {"enabled": False}}}})
        _, ax, _ = self.render("line")
        self.assertTrue(any(g.get_visible() for g in ax.get_ygridlines()))

    def test_reference_lines_keep_data_and_limits(self):
        _, baseline, _ = self.render("line")
        limits = baseline.get_ylim()
        _, ax, _ = self.render("line", {"display": {"reference_lines": {
            "horizontal": [{"value": 35, "label": "Target"}],
            "vertical": [{"value": 6, "label": "Event"}]}}})
        labelled = {line.get_label(): line for line in ax.lines}
        self.assertIn("Target", labelled)
        self.assertIn("Event", labelled)
        np.testing.assert_allclose(labelled["Target"].get_ydata(), [35, 35])
        np.testing.assert_allclose(ax.get_ylim(), limits)
        self.assertEqual(len(ax.lines[0].get_xdata()), 13)

    def test_disabled_reference_not_drawn(self):
        _, ax, _ = self.render("line", {"display": {"reference_lines": {
            "horizontal": [{"enabled": False, "value": 35, "label": "Hidden"}]}}})
        self.assertNotIn("Hidden", [line.get_label() for line in ax.lines])

    def test_date_reference_and_ticks(self):
        df = read_table(ROOT / "data/timeseries.csv")
        df["Time"] = pd.date_range("2026-11-01", periods=len(df)).strftime("%Y-%m-%d")
        _, ax, _ = self.render("line", {"options": {"x_datetime": True}, "display": {
            "reference_lines": {"vertical": [{"value": "2026-11-06", "label": "Date event"}]},
            "axes": {"x": {"date_format": "%m-%d", "date_interval": 3}}}}, data=df)
        self.assertIn("Date event", [line.get_label() for line in ax.lines])
        self.assertTrue(any("11-" in text.get_text() for text in ax.get_xticklabels()))

    def test_line_markers_do_not_downsample_curve(self):
        _, ax, _ = self.render("line", {"display": {"markers": {"enabled": True, "every": 3}}})
        self.assertEqual(len(ax.lines[0].get_xdata()), 13)
        self.assertEqual(ax.lines[0].get_markevery(), 3)

    def test_model_style_uses_raw_column(self):
        _, ax, _ = self.render("line", {"display": {"series": {
            "Model_A": {"color": "#123456", "linestyle": ":", "linewidth": 2.3}}}})
        self.assertEqual(ax.lines[0].get_color(), "#123456")
        self.assertEqual(ax.lines[0].get_linestyle(), ":")
        self.assertAlmostEqual(ax.lines[0].get_linewidth(), 2.3)

    def test_no_marker_means_no_marker(self):
        _, ax, _ = self.render("line", {"display": {"markers": {"enabled": False}}})
        self.assertIn(ax.lines[0].get_marker(), [None, "None", "none", "", " "])

    def test_legend_off(self):
        _, ax, _ = self.render("line", {"display": {"legend": {"enabled": False}}})
        self.assertIsNone(ax.get_legend())

    def test_colorbar_off(self):
        fig, _, _ = self.render("heatmap", {"display": {"colorbar": {"enabled": False}}})
        self.assertEqual(len(fig.axes), 1)

    def test_colorbar_horizontal(self):
        fig, ax, _ = self.render("heatmap", {"display": {"colorbar": {
            "orientation": "horizontal", "position": "bottom"}}})
        self.assertEqual(len(fig.axes), 2)
        self.assertLess(fig.axes[1].get_position().height, fig.axes[1].get_position().width)

    def test_axes_range_tickstep_and_labels(self):
        _, ax, _ = self.render("line", {"display": {"axes": {
            "y": {"limits": [0, 60], "step": 10, "format": ".0f"}}}})
        np.testing.assert_allclose(ax.get_ylim(), [0, 60])
        self.assertIn(30, ax.get_yticks())

    def test_horizontal_bar_roles_and_grid(self):
        _, ax, _ = self.render("bar", {"display": {"bar": {"horizontal": True},
            "grid": {"horizontal": {"enabled": False}, "vertical": {"enabled": True}}}})
        self.assertTrue(any(t.get_text() == "S1" for t in ax.get_yticklabels()))
        self.assertTrue(any(g.get_visible() for g in ax.get_xgridlines()))
        self.assertLessEqual(ax.get_xlim()[0], 0)

    def test_zero_line_can_be_disabled_without_affecting_points(self):
        _, ax, _ = self.render("residual", {"display": {"zero_line": {"enabled": False}}})
        self.assertEqual(len(ax.lines), 0)
        self.assertEqual(len(ax.collections[0].get_offsets()), 80)

    def test_identity_line_off(self):
        _, ax, _ = self.render("prediction", {"display": {"identity_line": {"enabled": False}}})
        self.assertEqual(len(ax.lines), 0)
        self.assertEqual(len(ax.collections[0].get_offsets()), 80)

    def test_title_default_and_enable(self):
        _, ax, _ = self.render("line", {"labels": {"title": "Test title"}})
        self.assertEqual(ax.get_title(), "")
        _, ax, _ = self.render("line", {"labels": {"title": "Test title"}, "style": {"title_enabled": True}})
        self.assertEqual(ax.get_title(), "Test title")

    def test_invalid_or_inapplicable_settings(self):
        cases = [
            ("network", {"grid": {"horizontal": {"enabled": True}}}),
            ("donut", {"axes": {"x": {"limits": [0, 1]}}}),
            ("line", {"bar": {"width": .6}}),
            ("line", {"grid": {"horizontal": {"enable": False}}}),
            ("line", {"grid": {"horizontal": {"enabled": "false"}}}),
            ("line", {"line": {"enabled": False}, "markers": {"enabled": False}}),
            ("line", {"line": {"enabled": False}, "markers": {"enabled": True, "every": 3}}),
            ("line", {"axes": {"y": {"ticks": [0, 1], "step": 1}}}),
            ("bar", {"axes": {"y": {"limits": [300, 600]}}}),
            ("bar", {"axes": {"x": {"step": 1}}}),
            ("correlation", {"colormap": {"limits": [-.5, .5]}}),
            ("scatter", {"colorbar": {"enabled": True}}),
            ("network", {"network": {"arrow_size": 15}}),
            ("line", {"series": {"Missing_model": {"color": "red"}}}),
            ("contour", {"contour": {"filled": False, "lines": False}}),
            ("errorbar", {"interval": {"enabled": False}, "points": {"enabled": False}}),
            ("residual", {"points": {"marker": "None"}}),
            ("prediction", {"points": {"alpha": 0}}),
            ("convergence", {"line": {"linestyle": "None"}}),
            ("convergence", {"series": {"Algorithm_A": {"linewidth": 0}}}),
            ("bubble", {"points": {"area": 40}}),
            ("pareto", {"pareto": {"front_linewidth": "oops"}}),
            ("contour", {"contour": {"filled": False, "lines": True, "line_width": 0}}),
        ]
        for kind, settings in cases:
            with self.subTest(kind=kind, settings=settings), self.assertRaises(ValueError):
                load_config(self.config(kind, {"display": settings}))

    def test_unknown_legacy_option_rejected(self):
        with self.assertRaises(ValueError):
            load_config(self.config("line", {"options": {"makrers": True}}))

    def test_export_metadata_contains_resolved_settings(self):
        path = self.config("line", {"display": {"grid": {"horizontal": {"enabled": False}}}})
        outputs = make_plot(path, formats=["png"])
        self.assertEqual(len(outputs), 1)
        self.assertTrue(outputs[0].is_file())
        meta = json.loads((self.temp / "line.metadata.json").read_text())
        self.assertEqual(meta["library_version"], "2.0.0")
        self.assertFalse(meta["config"]["display"]["grid"]["horizontal"]["enabled"])
        self.assertEqual(meta["rows_excluded"], 0)


if __name__ == "__main__":
    unittest.main()
