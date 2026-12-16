"""Map the project table to vote weeks. See docs/coding-report/issues/season-voting-rules.md."""

from dataclasses import dataclass

import pandas as pd


# Scores carry over, but the vote we model is the second week's pool.
SCORE_CARRY = {(3, 7), (7, 4), (10, 2), (14, 2), (28, 2), (29, 2)}
# A week with no separate, identifiable single pool is kept for prior summaries.
SPECIAL = {
    (8, 2): "pooled_dance_off", (8, 3): "possible_dance_off",
    (17, 5): "invalid_vote_window", (17, 6): "unclear_carry",
    (26, 2): "mixed_vote_windows", (27, 1): "two_nights",
    (30, 2): "pooled_votes", (33, 2): "pooled_votes", (34, 2): "pooled_votes",
}
NO_VOTE = {(28, 1), (29, 1)}
# Only these double eliminations are treated as one bottom-two decision.
DOUBLE = {(18, 2), (26, 1)}


@dataclass
class Round:
    season: int
    week: int                         # vote week
    method: str
    names: list[str]                  # eligible for the vote
    announcement: int | None
    score_weeks: tuple[int, ...]
    scores: list[float]               # decision roster, possibly smaller
    indices: list[int]                # positions in the voting roster
    eliminated: list[int]             # positions in the decision roster
    save: bool
    reason: str


def load_data(path):
    df = pd.read_csv(path)
    keys = ["season", "week", "celebrity_name"]
    if df[keys].isna().any().any() or df.duplicated(keys).any():
        raise ValueError("Incomplete or duplicate contestant-week keys")
    judges = df[[f"judge{i}_score" for i in range(1, 5)]]
    df["score"] = judges.where(judges > 0).sum(axis=1).round(6)
    df["out"] = df.results.eq("Eliminated Week " + df.week.astype(str))
    # Tom and Selma withdrew before the concurrent voting decision.
    df["eligible"] = (df.score > 0) & ~(
        df.results.eq("Withdrew") & (
            ((df.season == 9) & (df.week == 3)) | ((df.season == 31) & (df.week == 5))
        )
    )
    return df.sort_values(keys)


def build_rounds(df):
    for season, group in df.groupby("season"):
        season = int(season)
        method, = group.scoring_method.unique()
        if method not in {"rank", "percentage"}:
            raise ValueError(f"Invalid scoring_method in season {season}")
        weeks = {int(w): g.set_index("celebrity_name") for w, g in group.groupby("week")}
        for w, vote in weeks.items():
            key = (season, w)
            names = vote.index[vote.eligible].tolist()
            a = w + 1 if season in {1, 17} else w
            if key == (18, 1):
                a = 2
            if key == (18, 2) or a not in weeks:
                a = None
            out = [] if a is None else weeks[a].index[weeks[a].out].tolist()
            r = Round(season, w, method, names, a if out else None, (), [], [], [], False, "")
            if key in NO_VOTE:
                r.reason = "no_vote"
            elif key in SPECIAL:
                r.reason = SPECIAL[key]
            elif not out:
                r.reason = "no_elimination_constraint"
            elif len(out) > 1 and (season, a) not in DOUBLE:
                r.reason = "multiple_eliminations"
            else:
                # S18 W2 results came entirely from W1, including Diana Nyad.
                score_week = 1 if (season, a) == (18, 2) else a
                r.score_weeks = (a - 1, a) if (season, a) in SCORE_CARRY else (score_week,)
                decision = weeks[score_week]
                roster = decision.index[decision.eligible].tolist()
                if not set(out) <= set(roster) <= set(names):
                    raise ValueError(f"Roster mismatch in S{season} W{w}")
                parts = [weeks[j].loc[roster, "score"] for j in r.score_weeks]
                if any((part <= 0).any() for part in parts):
                    raise ValueError(f"Incomplete scores in S{season} W{w}")
                r.scores = sum(parts).round(6).tolist()
                r.indices = [names.index(name) for name in roster]
                r.eliminated = [roster.index(name) for name in out]
                r.save = 28 <= season <= 31 or (season == 14 and 5 <= a <= 7)
            yield r
