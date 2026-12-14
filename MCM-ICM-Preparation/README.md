# MCM / ICM Preparation

A shared workspace for mathematical modeling preparation, reusable code, and paper writing.

## Navigation

| Section | Contents | Entry |
| --- | --- | --- |
| Coding | Data preprocessing and nine baseline modules | [Coding guide](coding/README.md) |
| Mathematics | Methods organized by problem type | [Method index](math/README.md) |
| Writing | LaTeX v2 template and configurable Python plotting library | [Writing guide](writing/README.md) |
| Planning | Preparation schedule and calendar | [Plan](planning/备赛计划_2026-11至2027-01.md) · [Calendar](planning/美赛备赛_不含组会.ics) |

## Repository layout

```text
.
├── coding/
│   ├── baseline/                  # Nine modules: regression, trees, forecasting,
│   │                              # clustering, decisions, LP/MILP, networks, simulation
│   └── preprocessing/             # Six groups of data preparation tools
├── math/                          # Statistics, ML, optimization, simulation,
│                                  # forecasting, clustering, decision methods, graphs
├── writing/
│   ├── template/Latex_template_v2/ # Paper source, class, and example assets
│   └── 绘制代码模板/
│       ├── Python绘图库/           # 26 chart types, configurations, data, gallery
│       └── Python绘图库.zip        # Packaged copy
├── planning/                      # Preparation plan and calendar
├── docs/                          # Additional documentation
├── output/pdf/                    # Local template compilation logs
├── AGENTS.md                      # Assistant collaboration instructions
└── MEMORY.md                      # Reusable learning notes
```

## Working workflow

- **Modeler:** define assumptions, equations, parameters, and validation using the [mathematics index](math/README.md).
- **Coder:** prepare data with the [preprocessing toolkit](coding/preprocessing/README.md), then establish results with the [baseline library](coding/baseline/README.md).
- **Writer:** turn verified results into an explained argument, figures, and a typeset paper using the [writing resources](writing/README.md).

Start plotting with the [Python plotting guide](writing/绘制代码模板/Python绘图库/README.md), and typesetting with the [LaTeX v2 guide](writing/template/Latex_template_v2/README.md). Each tool documents its own dependencies and run commands.

Example data, text, and figures are demonstrations. Replace them with team results and check assumptions, units, references, and the compiled paper before submission.

The [older Chinese overview](docs/README_CN.md) is retained separately; use this page and the section guides for the current directory layout.
