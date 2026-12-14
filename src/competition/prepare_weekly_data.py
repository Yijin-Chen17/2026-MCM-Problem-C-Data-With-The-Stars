"""Build the basic contestant-week table from the original MCM dataset."""

import re
from pathlib import Path

import pandas as pd


DATASET_DIR = Path(__file__).resolve().parents[1] / "dataset"
SOURCE = DATASET_DIR / "2026_MCM_Problem_C_Data.csv"
OUTPUT = DATASET_DIR / "processed" / "contestant_week.csv"


def main():
    raw = pd.read_csv(SOURCE)
    score_columns_by_week = {}
    for column in raw.columns:
        match = re.fullmatch(r"week(\d+)_(judge\d+_score)", column)
        if match:
            week, judge_column = match.groups()
            score_columns_by_week.setdefault(int(week), {})[column] = judge_column

    score_columns = [column for columns in score_columns_by_week.values() for column in columns]
    contestants = raw.drop(columns=score_columns)
    weekly_parts = []
    last_scored_week = pd.Series(pd.NA, index=raw.index, dtype="Int64")
    for week, columns in sorted(score_columns_by_week.items()):
        scores = raw[list(columns)].rename(columns=columns)
        has_score = scores.gt(0).any(axis=1)
        last_scored_week.loc[has_score] = week
        weekly_parts.append(contestants.join(scores).assign(week=week))

    # An explicit result keeps the elimination week even if no score was recorded that week.
    elimination_week = contestants["results"].str.extract(r"^Eliminated Week (\d+)$")[0].astype("Int64")
    last_week = elimination_week.fillna(last_scored_week)
    weekly = pd.concat(weekly_parts)
    weekly = weekly.loc[weekly["week"].le(last_week.reindex(weekly.index)).fillna(False)].copy()
    # The late-season return to the rank method follows the contest's season-28 assumption.
    weekly["scoring_method"] = "rank"
    weekly.loc[weekly["season"].between(3, 27), "scoring_method"] = "percentage"
    front = ["season", "week", "celebrity_name", "scoring_method"]
    weekly = weekly[front + [column for column in weekly.columns if column not in front]]
    weekly = weekly.sort_values(["season", "week", "celebrity_name"])

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    weekly.to_csv(OUTPUT, index=False)
    print(f"Generated {len(weekly)} rows: {OUTPUT}")


if __name__ == "__main__":
    main()
