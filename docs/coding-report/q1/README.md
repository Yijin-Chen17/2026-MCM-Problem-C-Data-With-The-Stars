# 第一问 · 观众得票占比基线

输入是 [contestant_week.csv](../../../src/dataset/processed/contestant_week.csv)。结果按赛季、投票周、选手排列。每个模型给出当周票数占比的均值和 95% 边际区间。没有可靠的当周总票数时，不能由淘汰结果确定绝对票数。

## 在 NVIDIA 机器上运行

在仓库或压缩包解压后的根目录运行，建议用独立的 Python 3.11 或 3.12 环境。默认安装 [PyTorch 的 CUDA 12.8 版本](https://download.pytorch.org/whl/cu128/torch/)，适用于驱动支持该版本的 Windows x64 和 Linux x86_64。先用 `nvidia-smi` 检查机器能识别显卡。

```bash
python -m pip install -r src/competition/q1/requirements.txt
python src/competition/q1/baseline.py --device cuda
```

显式指定 cuda 时，CUDA 不可用会报错。用 `--device cpu` 可在已安装 CPU 版本 PyTorch 和 pandas 的环境运行。默认种子 2026，每个模型每周先抽 100000 组，每批 25000 组。可用 `--draws 10000 --batch-size 5000 --output outputs/q1-test` 试跑。批大小和抽样数需为正偶数。默认输出到 `outputs/q1`，重复运行覆盖同名结果。

## 先看哪几列

- [vote_shares.csv](../../../outputs/q1/vote_shares.csv) 每人每周一行。先筛选 `bayes_status=conditioned`。例如 `bayes_share=0.12` 代表平均占比 12%，`bayes_p025` 和 `bayes_p975` 给出区间两端。`is_mc_` 列用于同一行对照。各人区间端点不能相加。
- [week_diagnostics.csv](../../../outputs/q1/week_diagnostics.csv) 记录投票周 week、淘汰公布周 announcement_week、评分周 score_weeks、实际出局者、采用的规则和抽样诊断。某周没有独立约束时查看 reason。
- [summary.json](../../../outputs/q1/summary.json) 汇总运行设备、抽样设置、覆盖范围与一致性。

| 状态 | 含义 |
|---|---|
| conditioned | 淘汰结果约束下的估计，主要分析用这一组 |
| prior_only | 该周只给对称先验，所有人均值相同，不能据此判断人气 |
| no_vote / ineligible | 未开放投票或该人不参加该轮估计，保留行并留空 |
| low_ess | 有效样本量不足 500，需关注数值稳定性 |
| no_support | 预算内没有抽到可行解，留空并检查规则 |

## 两个模型的区别

1. **IS-MC** 按 [Algorithms 论文 §3.2.4，式 13–17](https://www.mdpi.com/1999-4893/19/9/780) 实现。作者在历史实验中也用了 Zipf 分布，这里选对照实验的均匀 Dirichlet 目标。提议分布一半用评委得分引导，另一半均匀采样，按混合密度校正权重，避免少量样本占据过大权重。救人周只要求出局者进入末两名。论文补充材料列出诊断表，未找到公开实现。
2. **约束贝叶斯** 参考 [Axioms 论文](https://www.mdpi.com/2075-1680/15/9/639) 和 [Zenodo 代码](https://doi.org/10.5281/zenodo.22032117)。普通季每人 Dirichlet 参数为 0.5，第 15 季为 1。按作者向量化采样程序改写为 PyTorch，保留符合约束的样本。评委救人时，按两人评委总分的负两倍做 softmax，用实际出局者对应的概率加权，代替再随机拒绝一次。与原文混合 MCMC 的目标分布在规则一致时相同，抽样算法不同。

[作者原始代码](upstream) 只有与第一问相关的两份文件，按 Zenodo 的 MIT 许可保留。原包的 MCMC 主程序缺少导入的 rule_helpers，原始文件仅供核对。运行入口为 [baseline.py](../../../src/competition/q1/baseline.py)。两种方法共用 [rounds.py](../../../src/competition/q1/rounds.py)，其中的赛制适配以项目[逐季核查](../issues/season-voting-rules.md)为依据。

## 规则与限制

- 使用 scoring_method 大类。评委分只加正值，保留奖励分。并列评委分取最小名次，综合名次和相同则观众票少者优先出局，这是跨季统一假设。
- 第 28–31 季的单淘汰和第 14 季第 5–7 周使用末两名约束。第 32 季起取消救人。退赛本身不给投票加约束。第 9 季第 3 周和第 31 季第 5 周将同时退赛者移出比较名单。
- 第 1、17 季按上周票配当周分，比较时仅保留决定当周仍在场者并重新归一化。第 18 季第 2 周的双淘汰约束第 1 周的分和票。第 26 季首周也按同轮末两名处理。其余多人出局、混合投票窗口、部分加赛按先验单列。
- 已知仅评分顺延的轮次按周总分相加近似。其余普通轮次默认同周分票。第 28、29 季首周没有观众票。未用最终名次强行约束决赛。该基线独立估计各周，未引入跨周人气趋势。
- retained 是通过赛制筛选的样本数，ess 是按权重折算的有效样本量。低于 500 时最多增至初始抽样量的 32 倍。样本充足只能降低抽样误差，不能消除真实票数未知造成的不确定性。

## 怎样理解一致性

mean_compatible 将估计均值代回赛制，普通周检查实际出局者是否末位，双淘汰核对两人集合，救人周只检查出局者是否落在末两名。prior_compatible_probability 是施加约束前符合相同条件的概率。二者均不衡量真实票数误差。用于反推的淘汰结果也用于回放，所以高一致率无法证明能预测未来淘汰。
