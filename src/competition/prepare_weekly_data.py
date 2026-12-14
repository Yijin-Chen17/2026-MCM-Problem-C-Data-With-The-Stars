"""保留原始评分，将选手宽表转换为带状态标记的选手—周表。"""
from pathlib import Path
import re

import pandas as pd

SRC = Path(__file__).resolve().parents[1]
INPUT = SRC / "dataset" / "2026_MCM_Problem_C_Data.csv"
OUTPUT = SRC / "dataset" / "processed" / "contestant_week.csv"


def main():
    data = pd.read_csv(INPUT)
    score_cols = [c for c in data if re.fullmatch(r"week\d+_judge\d+_score", c)]
    metadata = data.drop(columns=score_cols).copy()
    metadata.insert(0, "source_row", range(len(data)))
    records = []
    for week in range(1, 12):
        part = metadata.copy()
        part["week"] = week
        for judge in range(1, 5):
            part[f"judge{judge}_score"] = data[f"week{week}_judge{judge}_score"]
        records.append(part)
    weekly = pd.concat(records, ignore_index=True).sort_values(["source_row", "week"])
    judge_cols = [f"judge{i}_score" for i in range(1, 5)]
    numeric = weekly[judge_cols].apply(pd.to_numeric, errors="coerce")
    any_score = numeric.gt(0).any(axis=1)
    all_missing = numeric.isna().all(axis=1)
    any_zero = numeric.eq(0).any(axis=1)
    # 全季全体在该周均缺失，只表示数据中没有记录，不推断节目实际安排。
    week_has_record = weekly.groupby(["season", "week"])[judge_cols].transform(
        lambda col: col.notna().any()
    ).any(axis=1)
    weekly["score_status"] = "待核查"
    weekly.loc[all_missing & ~week_has_record, "score_status"] = "赛季该周无评分记录"
    weekly.loc[all_missing & week_has_record, "score_status"] = "该选手当周评分缺失"
    weekly.loc[any_zero & ~any_score, "score_status"] = "无评分（含零值）"
    weekly.loc[any_score & ~any_zero, "score_status"] = "有评分"
    weekly.loc[any_score & any_zero, "score_status"] = "正分与零值混合，待核查"
    weekly["score_above_10"] = numeric.gt(10).any(axis=1)
    weekly["result_withdrew"] = weekly["results"].eq("Withdrew")
    weekly["homestate_missing"] = weekly["celebrity_homestate"].isna()
    elimination_week = pd.to_numeric(weekly["results"].str.extract(r"^Eliminated Week (\d+)$")[0], errors="coerce")
    weekly["elimination_week_without_score"] = elimination_week.eq(weekly["week"]) & ~any_score
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(OUTPUT, index=False)
    print(f"已生成 {OUTPUT}，共 {len(weekly)} 条选手—周记录。")
    print(weekly["score_status"].value_counts().to_string())
    print(f"淘汰周无正评分：{weekly['elimination_week_without_score'].sum()} 条")


if __name__ == "__main__":
    main()
