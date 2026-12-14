# 23_surface · 三维响应面

此页由实际代码与当前示例配置自动生成；JSON展示的是**本例解析后的最终值**，包含继承默认值和单图覆盖。实际配置可省略采用默认值的字段。

更换数据映射、柱方向或网络方向后，允许模块/字段会随条件改变；运行 `python build_reference.py` 可更新。本页的display配置仅适用于当前图型，不应直接用于其他图型。

## 当前数据映射

```json
{
  "x": "X",
  "y": "Y",
  "z": "Z"
}
```

## 可用显示模块

| 模块 | 用途 |
|---|---|
| `axes` | 坐标名称外观、刻度和范围；只有对应坐标类型能使用的字段才列出 |
| `colorbar` | 连续颜色条；位置left/right/top/bottom需与方向一致 |
| `colormap` | 连续数值配色，reverse控制反转，limits控制数值范围 |
| `surface` | 三维视角、表面、三维网格与坐标面背景 |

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
        "label_pad": 15,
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
        "label_pad": 15,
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
      "z": {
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
      }
    },
    "colorbar": {
      "enabled": true,
      "label": "Objective value",
      "orientation": "vertical",
      "position": "right",
      "shrink": 0.65,
      "fraction": 0.05,
      "pad": 0.12,
      "ticks": null,
      "format": null,
      "font_size": 12
    },
    "colormap": {
      "name": "viridis",
      "reverse": false,
      "limits": null
    },
    "surface": {
      "elev": 28.0,
      "azim": -55.0,
      "alpha": 1.0,
      "edges": false,
      "edgecolor": "#555555",
      "edgewidth": 0.4,
      "grid": true,
      "pane_color": "#F2F2F2"
    }
  }
}
```

配置参考目录见[配置参考目录](../../配置项完整参考.md)。
