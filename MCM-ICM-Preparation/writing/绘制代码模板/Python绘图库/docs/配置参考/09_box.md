# 09_box · 箱线与样本点

此页由实际代码与当前示例配置自动生成；JSON展示的是**本例解析后的最终值**，包含继承默认值和单图覆盖。实际配置可省略采用默认值的字段。

更换数据映射、柱方向或网络方向后，允许模块/字段会随条件改变；运行 `python build_reference.py` 可更新。本页的display配置仅适用于当前图型，不应直接用于其他图型。

## 当前数据映射

```json
{
  "group": "Group",
  "value": "Value"
}
```

## 可用显示模块

| 模块 | 用途 |
|---|---|
| `axes` | 坐标名称外观、刻度和范围；只有对应坐标类型能使用的字段才列出 |
| `grid` | 普通二维网格；horizontal为水平，vertical为竖直，minor为数值轴次网格 |
| `reference_lines` | 有含义的参考线列表；每条参考线使用enabled/value/label/color/linestyle/linewidth字段 |
| `colors` | 离散类别或系列配色，不是连续色标 |
| `sample_points` | 箱线/小提琴的原始样本点；seed仅影响样本点的横向抖动位置 |
| `box` | 箱体、中位线、须线和端帽外观；不改变1.5IQR定义 |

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
        "tick_labels": null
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
      "horizontal": []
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
    "sample_points": {
      "enabled": true,
      "area": 9.0,
      "alpha": 0.55,
      "jitter": 0.08,
      "seed": 2026,
      "marker": "o"
    },
    "box": {
      "width": 0.48,
      "alpha": 0.28,
      "edgecolor": "#333333",
      "linewidth": 0.9,
      "median_color": "#333333",
      "median_width": 1.3,
      "whisker_color": "#333333",
      "whisker_width": 0.9,
      "cap_color": "#333333",
      "cap_width": 0.9
    }
  }
}
```

配置参考目录见[配置参考目录](../../配置项完整参考.md)。
