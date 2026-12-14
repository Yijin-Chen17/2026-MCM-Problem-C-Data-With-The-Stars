# Writing / 论文写作与图表资料库

本目录用于美赛论文排版与结果可视化，目前包含 **LaTeX v2 论文模板**和 **26 种图型的 Python 绘图库**。

## 资料导航

| 资料 | 用途 | 入口 |
| --- | --- | --- |
| LaTeX v2 模板 | 摘要、正文、公式、图表、文献和附录排版 | [模板说明](template/Latex_template_v2/README.md) |
| Python 绘图库 | 根据 CSV / Excel 数据及 JSON 配置生成插图 | [绘图库说明](绘制代码模板/Python绘图库/README.md) |
| 图型预览 | 选择图型、查看示例及配置 | [总览图](绘制代码模板/Python绘图库/图型总览.png) · [本地图集](绘制代码模板/Python绘图库/图集.html) |
| 环境与数据 | 安装依赖、核对输入字段与数据结构 | [环境配置](绘制代码模板/Python绘图库/环境配置指南.md) · [数据格式](绘制代码模板/Python绘图库/数据格式说明.md) |
| 绘图参数 | 设置标签、配色、图例、尺寸和导出格式 | [参数说明](绘制代码模板/Python绘图库/配置参数说明.md) · [完整参考](绘制代码模板/Python绘图库/配置项完整参考.md) |

## 目录结构

```text
writing/
├── README.md
├── template/Latex_template_v2/
│   ├── README.md
│   ├── mcmthesis-demo.tex       # 主文档
│   ├── mcmprep.cls             # 统一排版配置
│   ├── figures/                # 模板示例图片
│   └── code/                   # 代码排版示例
└── 绘制代码模板/
    ├── Python绘图库.zip         # 打包副本
    └── Python绘图库/
        ├── run.py              # 命令行入口
        ├── settings.json       # 共用字体、尺寸与导出设置
        ├── configs/            # 独立 JSON 配置
        ├── data/               # CSV / Excel 示例数据
        ├── mcmplots/           # 绘图实现
        ├── docs/配置参考/       # 各图型参数说明
        ├── figures/            # 插图导出目录
        └── 图集.html            # 本地预览入口
```

## 使用顺序

- **搭建论文框架：**将 `Latex_template_v2` 内完整内容上传到 Overleaf，以 `mcmthesis-demo.tex` 为主文档，选择 pdfLaTeX；修改队号、题号、标题与关键词，详细操作见模板说明。
- **跑通示例：**按环境配置指南安装依赖，在 `Python绘图库` 目录打开终端，执行：

  ```bash
  python run.py --config configs/01_line.json
  ```

- **接入正式结果：**按数据格式说明准备 CSV / Excel，复制相应 JSON 为独立任务配置，同步修改路径、列映射、单位、标签和输出名称。
- **插入论文：**检查导出的 PDF，再放入 LaTeX 模板的 `figures/`，由 LaTeX 管理图号、图注与交叉引用。
- **检查成稿：**在最终论文 PDF 中核对字号、单位、图例、裁切、引用与结论。

## 选图与排版要点

- 趋势用折线或区间带，方案比较用柱状图，分布用直方图、箱线图或小提琴图，模型检查用预测对观测、残差或 Q–Q 图；完整分类见绘图库说明。
- 当前共用设置为 16 × 10 cm、12pt、白底，导出 PDF / SVG / PNG；字体优先 Times New Roman，后备 DejaVu Serif。尺寸应按最终排版调整，缩放图片也会缩放图内文字。
- 优先检查 PDF 插图；PNG 默认 300 dpi。PDF 后缀不保证全部元素均为矢量。
- 图库输入、输出路径以 JSON 配置所在目录为基准；重复运行会覆盖同名输出，正式数据和配置应使用独立名称。
- 模板文字、示例图片和模拟数据只作演示，正式使用前替换，不能用示例结果支撑结论。
- 日常编辑使用解压后的目录；更新后如需分享 ZIP，应重新打包。

[返回仓库首页](../README.md)
