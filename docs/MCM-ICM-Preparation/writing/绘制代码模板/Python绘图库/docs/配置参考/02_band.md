# 02_band · 折线与区间带

此页由实际代码与当前示例配置自动生成；JSON展示的是**本例解析后的最终值**，包含继承默认值和单图覆盖。实际配置可省略采用默认值的字段。

更换数据映射、柱方向或网络方向后，允许模块/字段会随条件改变；运行 `python build_reference.py` 可更新。本页的display配置仅适用于当前图型，不应直接用于其他图型。

## 当前数据映射

```json
{
  "x": "Time",
  "y": "Prediction",
  "lower": "Lower",
  "upper": "Upper"
}
```

## 可用显示模块

| 模块 | 用途 |
|---|---|
| `axes` | 坐标名称外观、刻度和范围；只有对应坐标类型能使用的字段才列出 |
| `grid` | 普通二维网格；horizontal为水平，vertical为竖直，minor为数值轴次网格 |
| `reference_lines` | 有含义的参考线列表；每条参考线使用enabled/value/label/color/linestyle/linewidth字段 |
| `legend` | 系列/类别/参考含义图例；没有可解释对象时不绘制 |
| `colors` | 离散类别或系列配色，不是连续色标 |
| `line` | 数据曲线的可见性、粗细、线型和透明度 |
| `markers` | 曲线标记，size单位pt，every不减少曲线所使用的数据 |
| `fill` | 区间或雷达多边形的填充外观，不重新计算区间或执行标准化 |
| `boundary` | 区间带上下界的边界线 |

## 完整显示参考

- `null`表示自动或不进行额外设置；通常可以省略该字段。
- 字体/线宽单位pt；散点/节点面积为pt²；透明度0～1；旋转和视角用度。
- 数值格式采用`.1f`、`.0f`、`g`；日期采用strftime格式，例如`%m-%d`。
- 普通参考线列表当前可以为空；各参考线的配置格式见[配置参数说明](../../配置参数说明.md)。
- `series`为空时表示沿用默认系列样式；覆盖键使用真实列名。

```json
{
  "display": {
    "axes": {
      "x": {
        "label_size": 12,
        "label_pad": 4,
        "tick_size": 12,
        "tick_pad": 3.5,
        "rotation": 0,
        "limits": null,
        "ticks": null,
        "margin": null,
        "step": null,
        "format": null,
        "scientific": null
      },
      "y": {
        "label_size": 12,
        "label_pad": 4,
        "tick_size": 12,
        "tick_pad": 3.5,
        "rotation": 0,
        "limits": null,
        "ticks": null,
        "margin": null,
        "step": null,
        "format": null,
        "scientific": null
      },
      "spines": {
        "left": true,
        "bottom": true,
        "top": false,
        "right": false,
        "width": 0.8
      }
    },
    "grid": {
      "horizontal": {
        "enabled": true,
        "color": "#DDDDDD",
        "alpha": 0.7,
        "linestyle": "-",
        "linewidth": 0.5
      },
      "vertical": {
        "enabled": false,
        "color": "#DDDDDD",
        "alpha": 0.7,
        "linestyle": "-",
        "linewidth": 0.5
      },
      "minor": {
        "enabled": false,
        "color": "#DDDDDD",
        "alpha": 0.7,
        "linestyle": "-",
        "linewidth": 0.5
      }
    },
    "reference_lines": {
      "horizontal": [],
      "vertical": []
    },
    "legend": {
      "enabled": true,
      "title": "",
      "position": "outside_top",
      "columns": 1,
      "font_size": 12,
      "label_spacing": 0.5,
      "column_spacing": 2,
      "handletextpad": 0.8,
      "border": false,
      "pad": 0.3,
      "frame_alpha": 1.0
    },
    "colors": [
      "#0072B2",
      "#D55E00",
      "#009E73",
      "#CC79A7",
      "#E69F00",
      "#56B4E9",
      "#332288",
      "#666666"
    ],
    "line": {
      "enabled": true,
      "linewidth": 1.2,
      "linestyle": "-",
      "alpha": 1.0
    },
    "markers": {
      "enabled": false,
      "marker": "o",
      "size": 5,
      "edgecolor": "none",
      "edgewidth": 0.0,
      "every": 1
    },
    "fill": {
      "enabled": true,
      "alpha": 0.2,
      "edgecolor": "none",
      "linewidth": 0.0
    },
    "boundary": {
      "enabled": false,
      "color": "#0072B2",
      "linewidth": 1.0,
      "linestyle": ":"
    }
  }
}
```

配置参考目录见[配置参考目录](../../配置项完整参考.md)。
