# 美赛 LaTeX 模板 v2：官方 article 格式基准


## 1. 上传与编译

1. 将本版 ZIP 上传为新的 Overleaf 项目。
2. 主文档选择 `mcmthesis-demo.tex`，编译器选择 **pdfLaTeX**。
3. 点击 Recompile，等待图表引用和总页码更新，下载 PDF 确认可读。
4. 日常主要编辑 tex；需要调整统一格式时才修改 cls。

不需要上传或安装电脑上的 Times New Roman：newtxtext 和 newtxmath 提供官方示例使用的 Times 风格文字与数学字体。

## 2. 文件结构

```text
.
├── mcmthesis-demo.tex        # 主文件：队号、题号、年份、摘要、正文和文献
├── mcmprep.cls              # 新写的 article 配置层
├── README_从这里开始.md      # 中文使用说明与变更记录
├── .latexmkrc               # pdfLaTeX 编译模式
├── figures/                 # 正文实际引用的 10 张示例图片
└── code/                    # MATLAB / C++ 代码排版示例
```

主文件加载 mcmprep.cls，内部使用标准 article；不再加载旧 mcmthesis.cls，也不会继承旧类文件隐藏的字体和分页设置。

## 3. 格式设置

| 项目 | 本版设置 | 依据 |
| --- | --- | --- |
| 文档基础 | article，12pt | 用户提供的官方示例 |
| 纸张 | Letter，8.5 × 11in | 将标准 article 的默认纸张显式固定 |
| 左 / 上 / 下边距 | 1in | 官方示例 |
| 右边距 | 0.75in | 官方示例 |
| 正文字体 | newtxtext | 官方示例 |
| 数学字体 | newtxmath，在 AMS 宏包后加载 | 官方示例 |
| 左页眉文字 | Team # 编号 | 按用户要求保留旧版文字 |
| 右页眉文字 | Page n of N | 按用户要求保留旧版文字 |
| 页眉字体 | 12pt，Times 风格 | 只保留旧版文字，不保留其小字号或无衬线字体 |
| 页脚 | 空 | 官方示例 |
| 摘要页 | 官方三列表头，无页眉页脚 | 题号 / 当前年份及 Summary Sheet / 控制号 |
| 年份 | 自动读取编译时的年份 | 不写死 2026 或 2027 |
| 摘要标题与关键词 | 显示论文标题、Summary 小标题和 Keywords | 按用户最新要求恢复 |
| 正文编号 | 摘要后从 Page 1 开始 | 官方示例 |
| 总页数 N | 正文编号序列的最后一页 | 与 n 的编号口径一致，不包含未编号的摘要页 |
| 目录 | 默认开启，Contents 居中 | 按用户最新要求；略收紧章节条目间距，保持所有层级和字号 |
| 章节及段落 | article 默认字号、标题间距和段间距 | 去掉旧类文件的自定义压缩设置 |
| 图注、子图说明、代码及文献 | 不主动缩小，基础 12pt | 避免通过 small / footnotesize 压缩内容 |
| 定理编号 | Theorem / Corollary / Lemma 共用编号；Definition 独立 | 官方示例 |

12pt 是基础字号；公式上下标仍由数学规则缩小，章节标题按 article 的层次放大。图片里已经画好的文字不会随 LaTeX 字体设置自动改变。

页眉高度为 15pt，以容纳 12pt 页眉；没有额外改变四边边距。局部断行辅助不改变正文基础字号或行距。

## 4. 最先修改的位置

主文件开头：

```latex
\newcommand{\Problem}{E}
\newcommand{\Team}{1111111}
\newcommand{\ContestYear}{\number\year}
```

把题号、队号改为真实信息。年份保持自动，例如 2026 年编译显示 2026，2027 年编译显示 2027。

目录现已默认开启，Contents 标题水平居中；目录是 Page 1，Introduction 从下一页接着编号。如需临时关闭，将主文件中的 `\ShowContentstrue` 改为 `\ShowContentsfalse`。

论文标题和关键词集中在主文件开头的 PaperTitle、PaperKeywords 两项中修改。示例关键词为 Heat transfer; Thermodynamic system; CFD; Energy conservation。

## 5. 论文结构及用途

| 部分 | 用途 |
| --- | --- |
| 摘要 | 概括问题、方法、主要结果与建议 |
| 引言 | 说明背景、资料和具体研究任务 |
| 假设及符号表 | 解释简化条件，统一变量和单位 |
| 模型总览与子模型 | 展示建模路线、方程、参数、求解和结果 |
| 模型修正、比较与敏感性分析 | 检查合理性、改进效果与结论稳定性 |
| 优缺点与进一步讨论 | 说明适用范围、局限和建议 |
| 文献、信件、代码附录、AI 使用记录 | 标明来源，提供题目需要的补充交付 |

章节应随题目调整。样例仍混有浴缸、七鳃鳗、森林和数独等主题，不能将样例数字、图像或结论直接当作团队成果。

## 6. 图表和引用

旧 subfigure / tocloft 组合已替换为 subcaption 和标准 article 目录。组合图只有一个总图号，小图使用 (a)、(b)、(c)。

```latex
\begin{figure}[htbp]
  \centering
  \includegraphics[width=0.75\linewidth]{figure.png}
  \caption{A modeling workflow.}
  \label{fig:workflow-example}
\end{figure}
See Figure~\ref{fig:workflow-example}.
```

label 放在 caption 后，各对象标签必须唯一。公式用 eqref，图表用 ref，参考文献用 cite。

保留 thebibliography / bibitem 编号制，不混入 biblatex 后端。长网址通过 xurl 和 url 命令自然换行，不手动拆分。正式网页来源应补全作者/机构、标题、完整网址和实际访问日期；样本文献尚未核验。

## 7. 本版变更

- 新写 mcmprep.cls，使用标准 article 底座；保留 tex / cls / md / figures / code 结构。
- 使用官方纸张、边距、文字与数学字体；仅保留旧版左右页眉的文字。
- 摘要页保留官方表头和自动年份，恢复论文标题、Summary 小标题和关键词；摘要后从 1 开始编号，目录默认开启且标题居中。
- 保留 article 的正文标题与段间距设置；摘要标题及目录样式按用户最新要求单独配置。
- 子图改用 subcaption；图注和代码等使用正常基础字号，长代码自动换行。
- 保留前版对重复标签、无关海报、虚构 AI 记录等问题的清理。

## 8. 来源和边界

格式基准是用户在对话中提供的官方示例。

正文和排版例子改编自前版 mcmthesis-demo.tex。原模板作者包括 Zhaoli Wang、Liam Huang、latexstudio.net，原模板按 LaTeX Project Public License 1.3 或更新版本分发：https://www.latex-project.org/lppl.txt 。本版使用新命名的 mcmprep.cls，原始版本保留。

MATLAB / C++ 文件只是代码排版示例，没有执行；模型和旧引文未作真实性审核。

