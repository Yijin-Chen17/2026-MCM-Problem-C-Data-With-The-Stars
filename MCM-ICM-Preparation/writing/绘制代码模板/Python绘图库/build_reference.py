"""从实际校验规则生成逐图配置参考；不修改任何数据或配置。"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".cache" / "matplotlib"))

DESCRIPTIONS = {
    "axes": "坐标名称外观、刻度和范围；只有对应坐标类型能使用的字段才列出",
    "grid": "普通二维网格；horizontal为水平，vertical为竖直，minor为数值轴次网格",
    "reference_lines": "有含义的参考线列表；每条参考线使用enabled/value/label/color/linestyle/linewidth字段",
    "identity_line": "同量同单位的y=x等值参考；不是拟合线",
    "zero_line": "残差为0或相对基准无变化的参考线",
    "normal_line": "沿用既有均值/标准差定义的正态Q–Q参考线",
    "legend": "系列/类别/参考含义图例；没有可解释对象时不绘制",
    "colorbar": "连续颜色条；位置left/right/top/bottom需与方向一致",
    "colormap": "连续数值配色，reverse控制反转，limits控制数值范围",
    "colors": "离散类别或系列配色，不是连续色标",
    "series": "以columns中原始系列列名为键覆盖样式；允许的字段见使用手册",
    "line": "数据曲线的可见性、粗细、线型和透明度",
    "markers": "曲线标记，size单位pt，every不减少曲线所使用的数据",
    "points": "散点/区间中心点外观，area单位pt²；气泡由size映射决定面积",
    "annotations": "柱/区间等数值标注，或按明确ID标注点；二者字段不同",
    "fill": "区间或雷达多边形的填充外观，不重新计算区间或执行标准化",
    "boundary": "区间带上下界的边界线",
    "bubble": "最大气泡面积，保持面积与size成正比",
    "size_legend": "气泡面积图例，与组别图例和颜色条分别设置",
    "bar": "柱方向、宽度、间距、纹理或堆叠总量标注，仅列出当前图型适用项",
    "histogram": "直方图外观；分箱和频数/密度仍在options",
    "sample_points": "箱线/小提琴的原始样本点；seed仅影响样本点的横向抖动位置",
    "box": "箱体、中位线、须线和端帽外观；不改变1.5IQR定义",
    "violin": "小提琴外观和均值/中位/极值线显示；不新增密度估计方法",
    "heatmap": "格内数字、自动文字颜色和单元格边框/宽高比",
    "matrix": "相关矩阵全图/上三角/下三角及对角线；不改变计算结果",
    "interval": "已提供上下界的误差棒与端帽",
    "radar": "极坐标径向环、辐射线、刻度说明和有明确含义的阈值环",
    "tornado": "低/高参数设置对应端点与条带样式；不改变基准输出",
    "pareto": "候选前沿强调与可选连线，不新增优化求解",
    "contour": "色块、轮廓线和轮廓数字；levels仍在options",
    "surface": "三维视角、表面、三维网格与坐标面背景",
    "network": "节点/边/文字外观；箭头参数只在有向数据时出现",
    "donut": "环宽、起始角/方向、中心文字、总量、扇区百分比",
}


def main():
    from mcmplots.engine import load_config
    from mcmplots.catalog import CATALOG
    folder = ROOT / "docs" / "配置参考"
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for path in sorted((ROOT / "configs").glob("*.json")):
        cfg, _, _ = load_config(path)
        kind, display = cfg["kind"], cfg["display"]
        title = CATALOG[kind]
        rows.append(f'| [{path.stem} · {title}](docs/配置参考/{path.stem}.md) | ' + '、'.join(f'`{k}`' for k in display) + ' |')
        lines = [f'# {path.stem} · {title}', '',
            '此页由实际代码与当前示例配置自动生成；JSON展示的是**本例解析后的最终值**，包含继承默认值和单图覆盖。实际配置可省略采用默认值的字段。', '',
            '更换数据映射、柱方向或网络方向后，允许模块/字段会随条件改变；运行 `python build_reference.py` 可更新。本页的display配置仅适用于当前图型，不应直接用于其他图型。', '',
            '## 当前数据映射', '', '```json', json.dumps(cfg['columns'], ensure_ascii=False, indent=2), '```', '',
            '## 可用显示模块', '', '| 模块 | 用途 |', '|---|---|']
        for key in display:
            lines.append(f'| `{key}` | {DESCRIPTIONS.get(key,key)} |')
        lines += ['', '## 完整显示参考', '',
            '- `null`表示自动或不进行额外设置；通常可以省略该字段。',
            '- 字体/线宽单位pt；散点/节点面积为pt²；透明度0～1；旋转和视角用度。',
            '- 数值格式采用`.1f`、`.0f`、`g`；日期采用strftime格式，例如`%m-%d`。',
            '- 普通参考线列表当前可以为空；各参考线的配置格式见[配置参数说明](../../配置参数说明.md)。',
            '- `series`为空时表示沿用默认系列样式；覆盖键使用真实列名。', '',
            '```json', json.dumps({'display':display}, ensure_ascii=False, indent=2), '```', '',
            '配置参考目录见[配置参考目录](../../配置项完整参考.md)。', '']
        (folder / (path.stem + '.md')).write_text('\n'.join(lines), encoding='utf-8')
    intro = '''# 配置项完整参考（2.0）

使用前应阅读《配置参数说明》，并查阅对应图型的参考页。本目录与逐图字段由实际代码及当前26份示例自动生成，确保文档与代码采用一致的配置规则。

- 只在当前图型/数据映射成立时显示模块，对不适用模块或拼写错误字段进行校验。
- 单图日常配置保留常用开关；参考页列出高级参数和解析后的实际默认值，按需添加。
- `settings.json`只保留全图基础样式；`display`管理显示；`options`保留现有图型约定与计算参数。
- 散点/气泡切换类别group和连续color映射时，移除不再适用的模块：连续颜色使用colormap/colorbar，类别颜色使用colors和分类图例。二者不同时填写。
- 气泡面积由size映射与bubble.max_area决定，不另设固定points.area。
- 预测图关等值线后，关联图例可以保留设置；没有图例对象时不绘制。
- 横向/竖向柱切换后，数值参考线和坐标标签需对应新的物理方向；显式指定的网格设置不会自动变更。
- 网络只有options.directed=true时开放arrow_size；有向性来自数据定义，不得仅出于显示需要更改方向定义。
- 非显示性的新增统计计算、拟合/平滑、缺失处理、归一化或投影仍未开放。

| 图型参考 | 当前适用的display模块 |
|---|---|
'''
    (ROOT / '配置项完整参考.md').write_text(intro + '\n'.join(rows) + '\n\n更新参考：`python build_reference.py`。该命令只写说明文档，不修改数据或配置。\n', encoding='utf-8')
    print(f'已更新配置参考目录及{len(rows)}份逐图参考。')


if __name__ == '__main__':
    main()
