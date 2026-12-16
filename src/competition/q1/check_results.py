"""Replay the saved point estimates and summarize their Shannon-entropy certainty."""

import argparse
import json
from pathlib import Path

import pandas as pd
import torch

from baseline import MODELS, ROOT, worst_first
from rounds import build_rounds, load_data


KEYS = ["season", "week", "celebrity_name"]


@torch.inference_mode()
def replay(votes, diagnostics, data):
    original = data.set_index(KEYS)
    saved = votes.set_index(KEYS)
    if not saved.index.is_unique or set(original.index) != set(saved.index):
        raise ValueError("Contestant-week keys differ between estimates and source data")
    weekly = saved.groupby(level=["season", "week"])
    audit = diagnostics.set_index(["season", "week"])
    if not audit.index.is_unique:
        raise ValueError("Duplicate week diagnostics")
    exits = data.loc[data.out].groupby(["season", "week"]).celebrity_name.agg(" | ".join).to_dict()
    rows = []
    for r in build_rounds(data):
        key = (r.season, r.week)
        actual = exits.get((r.season, r.announcement), "")
        row = dict(season=r.season, week=r.week, announcement_week=r.announcement,
                   score_weeks="+".join(map(str, r.score_weeks)), scoring_method=r.method,
                   rule="judges_save" if r.save else (f"bottom_{len(r.eliminated)}" if r.eliminated else ""),
                   actual_eliminated=actual, skip_reason=r.reason)
        if actual != audit.loc[key, "eliminated"]:
            raise ValueError(f"Eliminated names in saved diagnostics do not match the input in {key}")
        week = weekly.get_group(key).droplevel(["season", "week"])
        for m in MODELS:
            row[m + "_status"] = audit.loc[key, m + "_status"]
            shares = week[m + "_share"].reindex(r.names)
            if r.reason or shares.isna().all():
                continue
            if shares.isna().any() or not shares.between(0, 1).all() or abs(shares.sum() - 1) > 1e-9:
                raise ValueError(f"Invalid vote shares for {m} in {key}")
            roster = [r.names[i] for i in r.indices]
            observed = {roster[i] for i in r.eliminated}
            count = 2 if r.save else len(observed)
            order = worst_first(
                torch.tensor([shares.tolist()], dtype=torch.float64),
                torch.tensor(r.scores, dtype=torch.float64),
                torch.tensor(r.indices), r.method,
            )[0, :count]
            candidates = [roster[i] for i in order.tolist()]
            compatible = observed.issubset(candidates)
            row[m + "_replayed_candidates"] = " | ".join(candidates)
            row[m + "_consistent"] = int(compatible)
            saved_flag = audit.loc[key, m + "_mean_compatible"]
            row[m + "_agrees_with_diagnostics"] = int(compatible == saved_flag)
        rows.append(row)
    result = pd.DataFrame(rows)
    result["announcement_week"] = result.announcement_week.astype("Int64")
    for model in MODELS:
        for suffix in ("consistent", "agrees_with_diagnostics"):
            col = f"{model}_{suffix}"
            result[col] = result.get(col, pd.Series(index=result.index, dtype="Int64")).astype("Int64")
    return result


def summarize(votes, checks, bins):
    summary = {
        "entropy_bins": bins,
        "observed_elimination_weeks": int(checks.actual_eliminated.ne("").sum()),
        "models": {},
    }
    for m in MODELS:
        matches = checks[m + "_consistent"].dropna()
        rows = votes.loc[votes[m + "_status"].eq("conditioned")]
        certainty = rows[m + "_certainty"]
        breakdown = {}
        for rule, group in checks.loc[matches.index].groupby(["scoring_method", "rule"]):
            flag = group[m + "_consistent"]
            breakdown[" / ".join(rule)] = {"evaluated": len(group), "consistent": int(flag.sum())}
        summary["models"][m] = dict(
            evaluated=len(matches), consistent=int(matches.sum()),
            consistency=float(matches.mean()) if len(matches) else None,
            diagnostic_disagreements=int(checks[m + "_agrees_with_diagnostics"].eq(0).sum()),
            rules=breakdown, conditioned_contestant_weeks=len(rows),
            mean_entropy_bits=float(rows[m + "_entropy_bits"].mean()) if len(rows) else None,
            mean_certainty=float(certainty.mean()) if len(rows) else None,
            median_certainty=float(certainty.median()) if len(rows) else None,
        )
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "src/dataset/processed/contestant_week.csv")
    parser.add_argument("--results", type=Path, default=ROOT / "outputs/q1")
    args = parser.parse_args()
    votes = pd.read_csv(args.results / "vote_shares.csv")
    audit = pd.read_csv(args.results / "week_diagnostics.csv", keep_default_na=False)
    for m in MODELS:
        audit[m + "_mean_compatible"] = pd.to_numeric(audit[m + "_mean_compatible"], errors="raise")
    bins = json.loads((args.results / "summary.json").read_text())["entropy_bins"]
    checks = replay(votes, audit, load_data(args.input))
    checks.to_csv(args.results / "consistency_check.csv", index=False)
    summary = json.dumps(summarize(votes, checks, bins), indent=2, allow_nan=False)
    (args.results / "evaluation_summary.json").write_text(summary + "\n", encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
