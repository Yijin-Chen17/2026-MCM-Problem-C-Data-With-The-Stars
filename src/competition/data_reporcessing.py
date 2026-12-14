from pathlib import Path
import re

import pandas as pd

# 根据脚本位置查找原始数据，不依赖运行命令时所在的目录。
data_path = Path(__file__).resolve().parents[1] / "dataset" / "2026_MCM_Problem_C_Data.csv"
df = pd.read_csv(data_path)

print(f"数据规模：{df.shape[0]} 行 × {df.shape[1]} 列")
print("\n字段名称：")
print(df.columns.to_list())
print("\n前 5 行：")
print(df.head().to_string(index=False))

# 整理评分字段，仅用于检查；原始数据不做修改。
score_columns = [c for c in df.columns if re.fullmatch(r"week\d+_judge\d+_score", c)]
scores = df.melt(
    id_vars=["season", "celebrity_name"], value_vars=score_columns,
    var_name="score_column", value_name="score",
)
parts = scores["score_column"].str.extract(r"week(\d+)_judge(\d+)_score")
scores["week"] = parts[0].astype(int)
scores["judge"] = parts[1].astype(int)
scores["numeric_score"] = pd.to_numeric(scores["score"], errors="coerce")
# 0 是淘汰后的标记；N/A 表示缺失，均不视为当周有效评分。
valid_scores = scores[scores["numeric_score"] > 0]

season_summary = df.groupby("season").size().rename("选手记录数").to_frame()
weeks = valid_scores.groupby("season")["week"].nunique().rename("有评分的周数")
season_summary = season_summary.join(weeks).fillna({"有评分的周数": 0})
print("\n各赛季的选手记录数及有评分的周数：")
print(season_summary.to_string())

# 用同一赛季、同一周实际出现正分的评委序号统计；不意味着评委身份固定。
judges = valid_scores.groupby(["season", "week"])["judge"].agg(
    评委人数="nunique", 评委序号=lambda x: ", ".join(map(str, sorted(x.unique())))
)
print("\n各赛季每周有评分的评委：")
print(judges.to_string())

print("\n各字段缺失值数量（N/A 按缺失值读取，0 不计为缺失）：")
print(df.isna().sum().to_string())
print("\nresults 原始结果类型及数量：")
print(df["results"].value_counts(dropna=False).to_string())

print("\n同一赛季内姓名重复的记录：")
duplicates = df[df.duplicated(["season", "celebrity_name"], keep=False)]
print(duplicates[["season", "celebrity_name", "results"]].to_string(index=False) if not duplicates.empty else "无")
print("\n跨记录重复出现的姓名（可能是参加不同赛季，并非一定有误）：")
repeated = df[df.duplicated("celebrity_name", keep=False)].sort_values(["celebrity_name", "season"])
print(repeated[["celebrity_name", "season"]].to_string(index=False) if not repeated.empty else "无")

# 超出常规 1–10 范围的值列为待核查项；加分等情况可能使其合理。
invalid_text = scores["score"].notna() & scores["numeric_score"].isna()
unusual_number = scores["numeric_score"].notna() & (scores["numeric_score"].lt(0) | scores["numeric_score"].gt(10))
unusual = scores[invalid_text | unusual_number]
print("\n待核查评分（非数字、负数或大于 10；0 和缺失值另有含义）：")
print(unusual[["season", "celebrity_name", "score_column", "score"]].to_string(index=False) if not unusual.empty else "无")
