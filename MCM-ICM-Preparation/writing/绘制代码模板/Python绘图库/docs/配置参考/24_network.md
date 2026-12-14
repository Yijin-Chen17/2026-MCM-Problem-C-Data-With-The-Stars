# 24_network · 加权网络

此页由实际代码与当前示例配置自动生成；JSON展示的是**本例解析后的最终值**，包含继承默认值和单图覆盖。实际配置可省略采用默认值的字段。

更换数据映射、柱方向或网络方向后，允许模块/字段会随条件改变；运行 `python build_reference.py` 可更新。本页的display配置仅适用于当前图型，不应直接用于其他图型。

## 当前数据映射

```json
{
  "source": "Source",
  "target": "Target",
  "weight": "Weight"
}
```

## 可用显示模块

| 模块 | 用途 |
|---|---|
| `network` | 节点/边/文字外观；箭头参数只在有向数据时出现 |

## 完整显示参考

- `null`表示自动或不进行额外设置；通常可以省略该字段。
- 字体/线宽单位pt；散点/节点面积为pt²；透明度0～1；旋转和视角用度。
- 数值格式采用`.1f`、`.0f`、`g`；日期采用strftime格式，例如`%m-%d`。
- 普通参考线列表当前可以为空；各参考线的配置格式见[配置参数说明](../../配置参数说明.md)。
- `series`为空时表示沿用默认系列样式；覆盖键使用真实列名。

```json
{
  "display": {
    "network": {
      "node_size": 700.0,
      "node_color": "#0072B2",
      "node_edgecolor": "white",
      "node_edgewidth": 1.0,
      "labels": true,
      "label_color": "white",
      "label_size": 12,
      "edge_color": "#9AA5B1",
      "edge_width_min": 0.7,
      "edge_width_max": 2.5,
      "edge_alpha": 1.0,
      "weight_labels": false,
      "weight_format": ".2g"
    }
  }
}
```

配置参考目录见[配置参考目录](../../配置项完整参考.md)。
