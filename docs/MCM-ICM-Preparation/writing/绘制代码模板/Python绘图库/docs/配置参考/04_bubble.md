# 04_bubble · 气泡图

此页由实际代码与当前示例配置自动生成；JSON展示的是**本例解析后的最终值**，包含继承默认值和单图覆盖。实际配置可省略采用默认值的字段。

更换数据映射、柱方向或网络方向后，允许模块/字段会随条件改变；运行 `python build_reference.py` 可更新。本页的display配置仅适用于当前图型，不应直接用于其他图型。

## 当前数据映射

```json
{
  "x": "Income",
  "y": "Access",
  "size": "Population",
  "color": "Intensity"
}
```

## 可用显示模块

| 模块 | 用途 |
|---|---|
| `axes` | 坐标名称外观、刻度和范围；只有对应坐标类型能使用的字段才列出 |
| `grid` | 普通二维网格；horizontal为水平，vertical为竖直，minor为数值轴次网格 |
| `reference_lines` | 有含义的参考线列表；每条参考线使用enabled/value/label/color/linestyle/linewidth字段 |
| `identity_line` | 同量同单位的y=x等值参考；不是拟合线 |
| `colorbar` | 连续颜色条；位置left/right/top/bottom需与方向一致 |
| `colormap` | 连续数值配色，reverse控制反转，limits控制数值范围 |
| `points` | 散点/区间中心点外观，area单位pt²；气泡由size映射决定面积 |
| `annotations` | 柱/区间等数值标注，或按明确ID标注点；二者字段不同 |
| `bubble` | 最大气泡面积，保持面积与size成正比 |
| `size_legend` | 气泡面积图例，与组别图例和颜色条分别设置 |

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
      },
      "equal": false
    },
    "grid": {
      "horizontal": {
        "enabled": false,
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
    "identity_line": {
      "enabled": false,
      "color": "#555555",
      "linestyle": "--",
      "linewidth": 1.1,
      "label": "Equal values"
    },
    "colorbar": {
      "enabled": true,
      "label": "Intensity",
      "orientation": "vertical",
      "position": "right",
      "shrink": 1.0,
      "fraction": 0.05,
      "pad": 0.03,
      "ticks": null,
      "format": null,
      "font_size": 12
    },
    "colormap": {
      "name": "viridis",
      "reverse": false,
      "limits": null
    },
    "points": {
      "marker": "o",
      "alpha": 0.8,
      "edgecolor": "white",
      "edgewidth": 0.35
    },
    "annotations": {
      "enabled": false,
      "font_size": 12,
      "color": "#222222",
      "offset": [
        0,
        4
      ],
      "ids": []
    },
    "bubble": {
      "max_area": 300.0
    },
    "size_legend": {
      "enabled": true,
      "title": "Population (thousand)",
      "values": null,
      "format": ".3g",
      "position": "outside_top",
      "font_size": 12,
      "pad": 0.3
    }
  }
}
```

配置参考目录见[配置参考目录](../../配置项完整参考.md)。
