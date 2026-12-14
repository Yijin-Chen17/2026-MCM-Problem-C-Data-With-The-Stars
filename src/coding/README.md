# Coding / 算法与代码脚手架资料库

本目录专为美国大学生数学建模竞赛（MCM/ICM）的**代码手（Coder）**打造。涵盖从**全流程防御性数据预处理**到**开箱即用的基准模型库（Baseline）**。所有代码均遵循工业级防御性编程标准与学术规范，拒绝黑盒 AutoML 流水线，支持参数透明化配置，并在 30 秒至 1 分钟内直出 300 DPI 学术高清图表与 Overleaf LaTeX 标准三线表。

---

## 📂 目录结构

```text
coding/
├── baseline/                                  # 基准模型库 (Baseline Models)
│   ├── requirements.txt                       # 基准模型依赖清单
│   ├── README.md                              # 基准模型库总览与索引
│   ├── 1-linear_regression/                   # 01 - 线性回归基准 (OLS)
│   │   ├── 1-linear_regression.py             # 核心实现类与绘图/LaTeX生成
│   │   ├── README.md                          # 30秒调用速查手册
│   │   └── GUIDE.md                           # LINE原则推导与论文写作模板
│   ├── 2-tree_models/                         # 02 - 树模型基准 (CART / RF / ET / GBR)
│   │   ├── 2-tree_models.py                   # 核心实现类 (双任务自适应与横向对比)
│   │   ├── README.md                          # 30秒调用速查手册
│   │   └── GUIDE.md                           # 数理机理、剪枝决策树与论文写作模板
│   └── 3-time_series/                         # 03 - 时间序列基准 (ARIMA / SARIMAX / ETS)
│       ├── 3-time_series.py                   # 核心实现类 (自适应定阶与未来置信带外推)
│       ├── README.md                          # 30秒调用速查手册
│       └── GUIDE.md                           # 平稳性推导、AIC/BIC寻优与论文写作模板
├── preprocessing/                             # 数据预处理工具箱 (Preprocessing Toolkit)
│   ├── requirements.txt                       # 预处理核心轻量依赖清单
│   ├── README.md                              # 预处理总览与题型处理工作流
│   ├── test_preprocessing_toolkit.py          # 预处理全套单元测试套件
│   ├── 01_eda_and_audit/                      # 数据体检、高阶矩与 Table 1 导出
│   ├── 02_strings_and_categorical/            # 数值剥离、类别映射与独热/目标编码
│   ├── 03_missing_and_outliers/               # IQR缩尾、PCHIP单调插值与KNN插补
│   ├── 04_transforms_and_scaling/             # Box-Cox/Yeo-Johnson正态化与综合评价无量纲化
│   ├── 05_timeseries_and_momentum/            # 因果时序滑动窗口、EWMA动量与Streak统计
│   └── 06_spatial_and_smoothing/              # SG局部多项式滤波求导、2D/3D空间网格剖分
└── README.md                                  # 本说明文件
```

---

## 🛠️ 模块索引与功能职责

### 1. 基准模型库 ([`coding/baseline/`](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/README.md))
在引入复杂机器学习或混合算法前建立坚实的精度与机理基准：

* [**01 - 线性回归基准模型 (1-linear_regression)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/1-linear_regression/README.md)
  * **算法类型**：普通最小二乘法（OLS 回归）
  * **核心功能**：Z-score/RobustScaler 特征缩放、Box-Cox 因变量正态化（自动逆变换还原物理量纲）、中心化二次项与交互项扩展、严密 LINE 原则假设检验（VIF 共线性降序表、Breusch-Pagan 异方差、Durbin-Watson 自相关、Jarque-Bera 正态性）、300 DPI 诊断图与 LaTeX 回归三线表。
  * **适用场景**：全局线性趋势分析、边际效应与弹性推导、可解释性政策建议制定。

* [**02 - 树模型基准模型 (2-tree_models)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/2-tree_models/README.md)
  * **算法类型**：CART 决策树、随机森林（Random Forest）、极端随机树（Extra-Trees）、梯度提升树（GBDT）
  * **核心功能**：回归与分类双任务自适应判别、全模型一键横向基准对比（`compare_all`）、泛化差距与过拟合体检（Generalization Gap 评级与 K 折 CV 抖动方差）、MDI 与 Permutation 双轨特征重要性互验、300 DPI 诊断大图与 LaTeX 三线表直出。
  * **适用场景**：非线性响应、高维变量交互效应捕获、进阶黑盒模型基准参照、支配性驱动因素排查。

* [**03 - 时间序列基准模型 (3-time_series)**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/baseline/3-time_series/README.md)
  * **算法类型**：ARIMA、SARIMAX（季节性与外生特征）、Holt-Winters 指数平滑（ETS）
  * **核心功能**：乱序与断裂时间戳防御对齐、ADF/KPSS 双重平稳性检验、自适应差分、AIC/BIC 定阶网格寻优、残差白噪声诊断、严格因果样本外回测、物理非负对数保护、未来 $h$ 步 80% 与 95% 置信带扇形图（Fan Chart）及 LaTeX 三线表直出。
  * **适用场景**：动态演化趋势外推、季节周期波动预测、外部协变量联合回归、不确定性发散区间量化。

---

### 2. 数据预处理工具箱 ([`coding/preprocessing/`](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/README.md))
提供针对结构化表格、微观时序事件流与空间连续轨迹的原子化清洗与特征衍生函数：

| 模块 | 核心算法与工具 | 典型交付产物 |
| :--- | :--- | :--- |
| [**01_eda_and_audit**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/01_eda_and_audit/README.md) | 数据质量审计、偏度/峰度高阶矩、零方差过滤、相关性热力图 | 论文 Table 1 描述性统计 LaTeX 三线表 |
| [**02_strings_and_categorical**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/02_strings_and_categorical/README.md) | 正则数值提取、二元映射、频数保护独热编码、5折CV目标编码 | 类别变量纯数值化特征矩阵 |
| [**03_missing_and_outliers**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/03_missing_and_outliers/README.md) | Tukey IQR 双端缩尾（保持样本量）、PCHIP 保形插值、KNN 插补 | 无极端异常与无过冲缺失修补数据集 |
| [**04_transforms_and_scaling**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/04_transforms_and_scaling/README.md) | Box-Cox/Yeo-Johnson 幂变换、效益/成本/区间最优正向化、TOPSIS 规范化 | 正态化特征分布与综合评价指标矩阵 |
| [**05_timeseries_and_momentum**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/05_timeseries_and_momentum/README.md) | 严格因果滑动窗口、EWMA 动量衰减模型、Streak 连胜/连败统计、差分滞后项 | 微观事件演化与动态动量衍生特征 |
| [**06_spatial_and_smoothing**](file:///Users/ricardo/Codes/MCM-ICM-Preparation/coding/preprocessing/06_spatial_and_smoothing/README.md) | Savitzky-Golay 局部多项式滤波解析求导、2D/3D 网格离散化、Haversine 矩阵 | 降噪连续轨迹（速度/加速度）与空间拓扑图 |

---

## ⚡ 代码手核心开发哲学与工程准则

1. **以人为主导，拒绝黑盒“无脑流水线”**：
   数学建模竞赛数据包含极强的现实物理/经济机理，严禁套用全自动黑盒 AutoML。脚手架必须保证参数高度透明、支持解耦调用，充分保障建模手对业务机理的自由裁量与人工干预。
2. **极高的工程健壮性与防御性编程（抗造性）**：
   赛场原始数据极其脏乱，代码库内置完善的防御机制，针对全空列、常量列（零方差）、$\pm\infty$ 极值、混合脏字符、小样本及不可分层样本进行容错降级与除零保护，确保脚本在实战中稳定运行、绝不轻易崩溃。
3. **架构规范：严格的“三件套（Tripartite Paradigm）”标准**：
   每个独立模型子目录均配备生产级代码 `*.py`、面向代码手的极简手册 `README.md`，以及面向建模手和论文手的学术理论指南与 Overleaf 即用写作模板 `GUIDE.md`。

---

## 📐 架构规范：严格的“三件套（Tripartite Paradigm）”

每一个算法模型或功能子目录，均严格遵循三件套交付标准：

1. **`[name].py`（生产级代码实现）**：
   * 面向对象或高内聚原子函数封装，完整类型注解；
   * 内置极端异常防御（空值兜底、常量列剔除、除零保护 $\epsilon = 10^{-12}$）；
   * 集成 300 DPI 学术制图引擎与 Overleaf LaTeX Booktabs 源码生成接口。
2. **`README.md`（极简调用速查手册）**：
   * 专为高压赛场代码手设计，直奔主题；
   * 提供 30 秒内可运行的 Quickstart 代码示例，以及穷尽所有参数与返回值的 API 字典。
3. **`GUIDE.md`（学术指南与论文论述模板）**：
   * 专为建模手与论文手设计；
   * 提供数理统计推导、超参数决策树依据、指标判定阈值，以及可直接嵌入论文的 LaTeX 公式块与学术英文段落。

---

## 📦 环境依赖与安装

为避免环境臃肿，依赖按功能层级严格解耦：

```bash
# 1. 基础预处理轻量栈 (numpy, pandas, scipy, matplotlib, seaborn)
pip install -r coding/preprocessing/requirements.txt

# 2. 统计学与基准模型进阶依赖 (增加 statsmodels, scikit-learn)
pip install -r coding/baseline/requirements.txt
```
