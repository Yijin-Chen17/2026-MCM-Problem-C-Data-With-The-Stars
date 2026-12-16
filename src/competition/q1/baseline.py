"""Question 1. Run from the repository root with --device cuda or cpu.

IS-MC: Algorithms 19(9), 780, equations 13--17 (defensive mixture).
Bayes: PyTorch adaptation of Chen et al.'s RuleSystem.likelihood_batch
and vectorized sampling, Zenodo 22032117. See docs/coding-report/q1/upstream/LICENSE.
"""

import argparse
import json
import math
from pathlib import Path

import pandas as pd
import torch

from rounds import build_rounds, load_data


ROOT = Path(__file__).resolve().parents[3]
MODELS = ("is_mc", "bayes")
ENTROPY_BINS = 20
ESTIMATE_FIELDS = ("share", "p025", "p975", "entropy_bits", "certainty")


def worst_first(votes, scores, indices, method):
    """Order the decision roster from worst to best under the scoring rule."""
    shares = votes.index_select(1, indices)
    if method == "percentage":
        support = shares / shares.sum(dim=1, keepdim=True) + scores / scores.sum()
        return support.argsort(dim=1, stable=True)
    # Competition ranks (1, 1, 3). On equal rank sums the lower fan vote loses.
    judge_rank = (scores[:, None] < scores).sum(dim=1) + 1
    fan_rank = votes_rank(shares)
    penalty = (judge_rank + fan_rank) * (len(scores) + 1) + fan_rank
    return penalty.argsort(dim=1, descending=True, stable=True)


def likelihood(votes, scores, indices, r, model):
    """Evaluate the observed exit set. Also return hard rule compatibility."""
    worst = worst_first(votes, scores, indices, r.method)
    first = r.eliminated[0]
    if r.save:
        bottom = worst[:, :2]
        ok = (bottom == first).any(dim=1)
        if model == "bayes":
            # Conditional probability of this exit, given the bottom two.
            other = torch.where(bottom[:, 0] == first, bottom[:, 1], bottom[:, 0])
            return ok * torch.sigmoid(2.0 * (scores[other] - scores[first])), ok
    elif len(r.eliminated) == 2:
        ok = (worst[:, :2] == first).any(dim=1) & (worst[:, :2] == r.eliminated[1]).any(dim=1)
    else:
        ok = worst[:, 0] == first
    return ok.to(votes.dtype), ok


def votes_rank(shares):
    # Continuous proposals have no ties almost surely. Use minimum rank for
    # exact ties, including ties when replaying estimated means.
    return (shares[:, :, None] < shares[:, None, :]).sum(dim=2) + 1


def propose(n, r, model, scores, indices):
    """Draw votes and return log(target / proposal) up to normalization."""
    d = len(r.names)
    opts = dict(dtype=scores.dtype, device=scores.device)
    if model == "bayes" or r.reason:
        alpha = 0.5 if model == "bayes" and r.season != 15 else 1.0
        p = torch.distributions.Dirichlet(torch.full((d,), alpha, **opts), validate_args=False)
        return p.sample((n,)), torch.zeros(n, **opts)
    # A 50% uniform component bounds the importance ratio by 2, even for small rosters.
    j = torch.full((d,), 1 / d, **opts)
    j[indices] = scores / scores.sum() * (len(scores) / d)
    a = 10 * (j + 0.1) / (1 + 0.1 * d)
    guided = torch.distributions.Dirichlet(a, validate_args=False)
    uniform = torch.distributions.Dirichlet(torch.ones_like(a), validate_args=False)
    v = torch.cat([guided.sample((n // 2,)), uniform.sample((n - n // 2,))])
    log_ratio = guided.log_prob(v) - uniform.log_prob(v)
    return v, -torch.logaddexp(log_ratio, torch.zeros_like(log_ratio))


def summarize(votes, weights):
    """Weighted marginal summaries for the share of each contestant."""
    mean = (votes * weights[:, None]).sum(dim=0)
    ordered, order = votes.sort(dim=0)
    cdf = weights[order].cumsum(dim=0).T.contiguous()
    levels = votes.new_tensor([0.025, 0.975]).repeat(len(mean), 1)
    idx = torch.searchsorted(cdf, levels).clamp_max(len(weights) - 1)
    lo, hi = ordered.T.gather(1, idx).T
    # Fixed 5 percentage point bins. Use each draw's normalized weight.
    bin_indices = (votes * ENTROPY_BINS).long().clamp_max(ENTROPY_BINS - 1)
    mass = votes.new_zeros((ENTROPY_BINS, votes.shape[1]))
    mass.scatter_add_(0, bin_indices, weights[:, None].expand_as(votes))
    entropy = -(mass * mass.clamp_min(torch.finfo(votes.dtype).tiny).log2()).sum(dim=0)
    certainty = (1 - entropy / math.log2(ENTROPY_BINS)).clamp(0, 1)
    return torch.stack((mean, lo, hi, entropy, certainty), dim=1)


def estimate(r, model, args):
    scores = torch.tensor(r.scores, device=args.device, dtype=torch.float64)
    indices = torch.tensor(r.indices, device=args.device, dtype=torch.long)
    info = {"status": "prior_only" if r.reason else "conditioned"}
    if r.reason == "no_vote" or not r.names:
        return {"status": "no_vote"}, {}
    blocks, logs, prior_mass = [], [], []
    draws = 0
    # Keep only positive-weight draws. A small ESS triggers extra sampling.
    for attempt in range(6):
        for _ in range(2 ** max(0, attempt - 1)):
            remaining = args.draws
            while remaining:
                n = min(remaining, args.batch_size)
                v, logw = propose(n, r, model, scores, indices)
                if not r.reason:
                    prob, ok = likelihood(v, scores, indices, r, model)
                    # How often would the prior alone place the observed exit
                    # in the required position(s), before imposing the result?
                    prior_mass.append(torch.stack([(logw.exp() * ok).sum(), logw.exp().sum()]))
                    v, logw = v[ok], logw[ok] + prob[ok].log()
                blocks.append(v)
                logs.append(logw)
                draws += n
                remaining -= n
        weights = torch.cat(logs).softmax(dim=0)
        ess = float(1 / weights.square().sum()) if len(weights) else 0.0
        if ess >= 500 or r.reason:
            break
    info.update(draws=draws, retained=len(weights), ess=ess)
    if prior_mass:
        match, total = torch.stack(prior_mass).sum(dim=0)
        info["prior_compatible_probability"] = float(match / total)
    if not len(weights):
        return {**info, "status": "no_support"}, {}
    stats = summarize(torch.cat(blocks), weights)
    if r.reason:
        # Exchangeable priors have identical marginals. Avoid spurious ordering
        # from finite Monte Carlo noise when there is no result to learn from.
        stats[:, 0] = 1 / len(r.names)
        stats[:, 1:] = stats[:, 1:].mean(dim=0)
    else:
        _, compatible = likelihood(stats[:, 0][None, :], scores, indices, r, model)
        info["mean_compatible"] = int(compatible.item())
        if ess < 500:
            info["status"] = "low_ess"
    return info, dict(zip(r.names, stats.cpu().tolist()))


@torch.inference_mode()
def run(args):
    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA unavailable. Check the NVIDIA driver and CUDA build of torch, or pass --device cpu.")
    if args.device == "cpu":
        torch.set_num_threads(1)
    df = load_data(args.input)
    exits = df.loc[df.out].groupby(["season", "week"]).celebrity_name.agg(" | ".join).to_dict()
    weekly, estimates = [], []
    for r in build_rounds(df):
        row = dict(season=r.season, week=r.week, scoring_method=r.method,
                   announcement_week=r.announcement, score_weeks="+".join(map(str, r.score_weeks)),
                   eliminated=exits.get((r.season, r.announcement), ""),
                   rule="judges_save" if r.save else ("bottom_" + str(len(r.eliminated)) if r.eliminated else ""),
                   reason=r.reason)
        values = {}
        for k, model in enumerate(MODELS):
            torch.manual_seed(args.seed + r.season * 1000 + r.week * 10 + k)
            info, values[model] = estimate(r, model, args)
            row.update({f"{model}_{name}": value for name, value in info.items()})
        weekly.append(row)
        for name in r.names:
            rec = dict(season=r.season, week=r.week, celebrity_name=name)
            for m in MODELS:
                for col, x in zip(ESTIMATE_FIELDS, values[m].get(name, [])):
                    rec[f"{m}_{col}"] = x
            estimates.append(rec)
    audit = pd.DataFrame(weekly)
    audit["announcement_week"] = audit.announcement_week.astype("Int64")
    if audit.announcement_week.notna().sum() != len(exits):
        raise ValueError("Check vote-to-announcement alignment against the input")
    for m in MODELS:
        for suffix in ("draws", "retained", "mean_compatible"):
            col = f"{m}_{suffix}"
            if col in audit:
                audit[col] = audit[col].astype("Int64")
    keys = ["season", "week", "celebrity_name"]
    out = df[keys + ["eligible"]].merge(pd.DataFrame(estimates), on=keys, how="left", validate="1:1")
    status = ["season", "week", "scoring_method", "announcement_week", "reason", "is_mc_status", "bayes_status"]
    out = out.merge(audit[status], on=["season", "week"], validate="m:1")
    for m in MODELS:
        out.loc[~out.eligible, m + "_status"] = "ineligible"
        totals = out.groupby(["season", "week"])[m + "_share"].sum(min_count=1).dropna()
        if (totals.sub(1).abs() > 1e-9).any():
            raise ValueError(f"Invalid vote shares for {m}")
    summary = dict(device=args.device, torch=torch.__version__, seed=args.seed, draws=args.draws,
                   batch_size=args.batch_size, weeks=len(weekly), rows=len(out),
                   entropy_bins=ENTROPY_BINS,
                   observed_eliminations=int(df.out.sum()),
                   observed_elimination_weeks=int(df.loc[df.out, ["season", "week"]].drop_duplicates().shape[0]))
    if args.device == "cuda":
        summary["gpu"] = torch.cuda.get_device_name()
    for m in MODELS:
        supported = audit.get(m + "_mean_compatible", pd.Series(dtype=float)).dropna()
        prior = audit.get(m + "_prior_compatible_probability", pd.Series(dtype=float)).dropna()
        summary[m] = dict(status_counts=audit[m + "_status"].value_counts().to_dict(),
                          mean_prior_compatible_probability=float(prior.mean()) if len(prior) else None,
                          compatible=int(supported.sum()), evaluated=len(supported),
                          consistency=float(supported.mean()) if len(supported) else None)
    args.output.mkdir(parents=True, exist_ok=True)
    out.drop(columns="eligible").to_csv(args.output / "vote_shares.csv", index=False)
    audit.to_csv(args.output / "week_diagnostics.csv", index=False)
    report = json.dumps(summary, indent=2, allow_nan=False)
    (args.output / "summary.json").write_text(report + "\n", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "src/dataset/processed/contestant_week.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "outputs/q1")
    parser.add_argument("--device", choices=["cpu", "cuda"], default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--draws", type=int, default=100000, help="Initial proposals per model and week")
    parser.add_argument("--batch-size", type=int, default=25000)
    parser.add_argument("--seed", type=int, default=2026)
    args = parser.parse_args()
    if any(x <= 0 or x % 2 for x in [args.draws, args.batch_size]):
        parser.error("--draws and --batch-size must be positive even numbers")
    run(args)
