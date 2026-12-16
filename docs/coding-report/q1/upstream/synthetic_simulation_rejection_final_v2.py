from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from tqdm import tqdm


def deterministic_seed(parts: Sequence[int]) -> int:
    seq = np.random.SeedSequence([int(x) for x in parts])
    return int(seq.generate_state(1, dtype=np.uint32)[0])


def softmax_1d(x: np.ndarray) -> np.ndarray:
    z = x - np.max(x)
    e = np.exp(z)
    return e / e.sum()


def safe_spearman(x: np.ndarray, y: np.ndarray) -> float:
    value = stats.spearmanr(x, y).correlation
    if np.isnan(value):
        return 1.0 if np.allclose(x, y) else 0.0
    return float(value)


def top_k_overlap(x: np.ndarray, y: np.ndarray, k: int = 3) -> float:
    k = min(k, len(x))
    a = set(np.argsort(-x, kind="stable")[:k])
    b = set(np.argsort(-y, kind="stable")[:k])
    return len(a & b) / k


def top_k_exact(x: np.ndarray, y: np.ndarray, k: int = 3) -> float:
    k = min(k, len(x))
    a = set(np.argsort(-x, kind="stable")[:k])
    b = set(np.argsort(-y, kind="stable")[:k])
    return float(a == b)


@dataclass(frozen=True)
class SyntheticCase:
    truth_model: str
    n_contestants: int
    replicate: int
    true_share: np.ndarray
    judge_scores: np.ndarray


class SyntheticDataGenerator:
    def __init__(
        self,
        simulation_seed: int,
        truth_alpha: float,
        softmax_sigma: float,
        judge_fan_correlation: float,
        judge_noise_sd: float,
    ) -> None:
        self.simulation_seed = int(simulation_seed)
        self.truth_alpha = float(truth_alpha)
        self.softmax_sigma = float(softmax_sigma)
        self.judge_fan_correlation = float(judge_fan_correlation)
        self.judge_noise_sd = float(judge_noise_sd)

    def generate(
        self,
        truth_model: str,
        n_contestants: int,
        replicate: int,
        truth_index: int,
    ) -> SyntheticCase:
        rng = np.random.default_rng(
            deterministic_seed(
                [self.simulation_seed, truth_index, n_contestants, replicate, 101]
            )
        )

        quality = rng.normal(0.0, 1.0, n_contestants)
        judge_noise = rng.normal(0.0, self.judge_noise_sd, n_contestants)
        judge_scores = np.clip(20.0 + 4.0 * quality + judge_noise, 8.0, 30.0)

        if truth_model == "dirichlet":
            true_share = rng.dirichlet(
                np.full(n_contestants, self.truth_alpha, dtype=float)
            )
        elif truth_model == "softmax_longtail":
            q = (quality - quality.mean()) / max(quality.std(ddof=0), 1e-12)
            noise = rng.normal(0.0, 1.0, n_contestants)
            rho = self.judge_fan_correlation
            logits = self.softmax_sigma * (
                rho * q + math.sqrt(1.0 - rho**2) * noise
            )
            true_share = softmax_1d(logits)
        else:
            raise ValueError(f"Unsupported truth model: {truth_model}")

        return SyntheticCase(
            truth_model=truth_model,
            n_contestants=n_contestants,
            replicate=replicate,
            true_share=true_share,
            judge_scores=judge_scores,
        )


class RuleSystem:
    def __init__(self, lambda_judge: float = 2.0) -> None:
        self.lambda_judge = float(lambda_judge)

    @staticmethod
    def judge_ranks(judge_scores: np.ndarray) -> np.ndarray:
        order = np.argsort(-judge_scores, kind="stable")
        ranks = np.empty(len(judge_scores), dtype=np.int16)
        ranks[order] = np.arange(1, len(judge_scores) + 1, dtype=np.int16)
        return ranks

    @staticmethod
    def fan_ranks_batch(samples: np.ndarray) -> np.ndarray:
        order = np.argsort(-samples, axis=1, kind="stable")
        ranks = np.empty_like(order, dtype=np.int16)
        rows = np.arange(samples.shape[0])[:, None]
        ranks[rows, order] = np.arange(
            1, samples.shape[1] + 1, dtype=np.int16
        )
        return ranks

    def simulate_elimination(
        self,
        rule: str,
        true_share: np.ndarray,
        judge_scores: np.ndarray,
        rng: np.random.Generator,
    ) -> int:
        judge_rank = self.judge_ranks(judge_scores)
        fan_rank = self.fan_ranks_batch(true_share.reshape(1, -1))[0]

        if rule == "rank":
            penalty = judge_rank + fan_rank
            worst = np.flatnonzero(penalty == penalty.max())
            return int(rng.choice(worst))

        if rule == "percentage":
            survival = judge_scores / judge_scores.sum() + true_share
            worst = np.flatnonzero(survival == survival.min())
            return int(rng.choice(worst))

        if rule == "judges_save":
            penalty = judge_rank + fan_rank
            bottom_two = np.argsort(penalty, kind="stable")[-2:]
            probabilities = softmax_1d(
                -self.lambda_judge * judge_scores[bottom_two]
            )
            return int(rng.choice(bottom_two, p=probabilities))

        raise ValueError(f"Unsupported rule: {rule}")

    def likelihood_batch(
        self,
        rule: str,
        samples: np.ndarray,
        judge_scores: np.ndarray,
        observed_eliminated: int,
    ) -> np.ndarray:
        batch_size = samples.shape[0]

        if rule == "percentage":
            survival = samples + (judge_scores / judge_scores.sum())[None, :]
            minimum = survival.min(axis=1)
            return np.isclose(
                survival[:, observed_eliminated], minimum, rtol=0.0, atol=1e-14
            ).astype(float)

        judge_rank = self.judge_ranks(judge_scores)
        fan_rank = self.fan_ranks_batch(samples)
        penalty = fan_rank + judge_rank[None, :]

        if rule == "rank":
            return (
                penalty[:, observed_eliminated] == penalty.max(axis=1)
            ).astype(float)

        if rule == "judges_save":
            bottom_two = np.argsort(
                penalty, axis=1, kind="stable"
            )[:, -2:]
            contains = np.any(bottom_two == observed_eliminated, axis=1)
            likelihood = np.zeros(batch_size, dtype=float)
            valid_rows = np.flatnonzero(contains)
            if len(valid_rows) == 0:
                return likelihood

            valid_bottom = bottom_two[valid_rows]
            scores = judge_scores[valid_bottom]
            logits = -self.lambda_judge * scores
            logits -= logits.max(axis=1, keepdims=True)
            probabilities = np.exp(logits)
            probabilities /= probabilities.sum(axis=1, keepdims=True)
            observed_position = valid_bottom == observed_eliminated
            likelihood[valid_rows] = probabilities[observed_position]
            return likelihood

        raise ValueError(f"Unsupported rule: {rule}")

    def point_elimination(
        self,
        rule: str,
        public_share: np.ndarray,
        judge_scores: np.ndarray,
    ) -> int:
        judge_rank = self.judge_ranks(judge_scores)
        fan_rank = self.fan_ranks_batch(public_share.reshape(1, -1))[0]

        if rule == "rank":
            return int(np.argmax(judge_rank + fan_rank))

        if rule == "percentage":
            return int(
                np.argmin(judge_scores / judge_scores.sum() + public_share)
            )

        if rule == "judges_save":
            penalty = judge_rank + fan_rank
            bottom_two = np.argsort(penalty, kind="stable")[-2:]
            probabilities = softmax_1d(
                -self.lambda_judge * judge_scores[bottom_two]
            )
            return int(bottom_two[np.argmax(probabilities)])

        raise ValueError(f"Unsupported rule: {rule}")


@dataclass
class RejectionDiagnostics:
    accepted_draws: int
    proposed_draws: int
    acceptance_rate: float
    batches: int


class VectorizedRejectionSampler:
    def __init__(
        self,
        prior_alpha: float,
        target_draws: int,
        batch_size: int,
        max_proposals: int,
        rule_system: RuleSystem,
    ) -> None:
        self.prior_alpha = float(prior_alpha)
        self.target_draws = int(target_draws)
        self.batch_size = int(batch_size)
        self.max_proposals = int(max_proposals)
        self.rule_system = rule_system

    def sample(
        self,
        rule: str,
        judge_scores: np.ndarray,
        observed_eliminated: int,
        seed: int,
    ) -> Tuple[np.ndarray, RejectionDiagnostics]:
        rng = np.random.default_rng(seed)
        alpha = np.full(len(judge_scores), self.prior_alpha)
        blocks: List[np.ndarray] = []
        accepted_count = 0
        raw_accepted_count = 0
        proposed_count = 0
        batches = 0

        while accepted_count < self.target_draws:
            remaining = self.max_proposals - proposed_count
            if remaining <= 0:
                raise RuntimeError(
                    "Maximum proposal limit reached before enough posterior "
                    f"draws were obtained: accepted={accepted_count}, "
                    f"proposed={proposed_count}."
                )

            current_batch = min(self.batch_size, remaining)
            candidates = rng.dirichlet(alpha, size=current_batch)
            likelihood = self.rule_system.likelihood_batch(
                rule, candidates, judge_scores, observed_eliminated
            )
            accepted = candidates[rng.random(current_batch) <= likelihood]
            raw_accepted_count += len(accepted)

            if len(accepted) > 0:
                needed = self.target_draws - accepted_count
                accepted = accepted[:needed]
                blocks.append(accepted)
                accepted_count += len(accepted)

            proposed_count += current_batch
            batches += 1

        draws = np.vstack(blocks)
        return draws, RejectionDiagnostics(
            accepted_draws=len(draws),
            proposed_draws=proposed_count,
            acceptance_rate=raw_accepted_count / proposed_count,
            batches=batches,
        )


@dataclass
class MCMCDiagnostics:
    acceptance_rate: float
    local_acceptance_rate: float
    global_acceptance_rate: float


class MixedMCMCSampler:
    def __init__(
        self,
        prior_alpha: float,
        n_iter: int,
        burn_in: int,
        seeds: Sequence[int],
        local_steps: int,
        global_probability: float,
        rule_system: RuleSystem,
    ) -> None:
        self.prior_alpha = float(prior_alpha)
        self.n_iter = int(n_iter)
        self.burn_in = int(burn_in)
        self.seeds = [int(x) for x in seeds]
        self.local_steps = int(local_steps)
        self.global_probability = float(global_probability)
        self.rule_system = rule_system

    @staticmethod
    def pairwise_proposal(
        rng: np.random.Generator,
        current: np.ndarray,
        alpha: np.ndarray,
    ) -> np.ndarray:
        i, j = rng.choice(len(current), size=2, replace=False)
        total = current[i] + current[j]
        split = rng.beta(alpha[i], alpha[j])
        proposal = current.copy()
        proposal[i] = total * split
        proposal[j] = total * (1.0 - split)
        return proposal

    def initialize(
        self,
        rng: np.random.Generator,
        alpha: np.ndarray,
        rule: str,
        judge_scores: np.ndarray,
        observed_eliminated: int,
    ) -> Tuple[np.ndarray, float]:
        for _ in range(200_000):
            current = rng.dirichlet(alpha)
            likelihood = self.rule_system.likelihood_batch(
                rule, current.reshape(1, -1), judge_scores, observed_eliminated
            )[0]
            if likelihood > 0:
                return current, float(likelihood)
        raise RuntimeError("Could not initialize a positive-likelihood MCMC state.")

    def sample_chain(
        self,
        rule: str,
        judge_scores: np.ndarray,
        observed_eliminated: int,
        seed: int,
    ) -> Tuple[np.ndarray, MCMCDiagnostics]:
        rng = np.random.default_rng(seed)
        alpha = np.full(len(judge_scores), self.prior_alpha)
        current, current_likelihood = self.initialize(
            rng, alpha, rule, judge_scores, observed_eliminated
        )
        chain = np.empty((self.n_iter, len(judge_scores)), dtype=float)

        total = accepted_total = 0
        local_total = accepted_local = 0
        global_total = accepted_global = 0

        for iteration in range(self.n_iter):
            if rng.random() < self.global_probability:
                total += 1
                global_total += 1
                proposal = rng.dirichlet(alpha)
                proposal_likelihood = self.rule_system.likelihood_batch(
                    rule,
                    proposal.reshape(1, -1),
                    judge_scores,
                    observed_eliminated,
                )[0]
                accept = False
                if proposal_likelihood > 0:
                    log_ratio = math.log(proposal_likelihood) - math.log(
                        current_likelihood
                    )
                    accept = math.log(max(rng.random(), 1e-300)) < min(
                        0.0, log_ratio
                    )
                if accept:
                    current = proposal
                    current_likelihood = float(proposal_likelihood)
                    accepted_total += 1
                    accepted_global += 1

            for _ in range(self.local_steps):
                total += 1
                local_total += 1
                proposal = self.pairwise_proposal(rng, current, alpha)
                proposal_likelihood = self.rule_system.likelihood_batch(
                    rule,
                    proposal.reshape(1, -1),
                    judge_scores,
                    observed_eliminated,
                )[0]
                accept = False
                if proposal_likelihood > 0:
                    log_ratio = math.log(proposal_likelihood) - math.log(
                        current_likelihood
                    )
                    accept = math.log(max(rng.random(), 1e-300)) < min(
                        0.0, log_ratio
                    )
                if accept:
                    current = proposal
                    current_likelihood = float(proposal_likelihood)
                    accepted_total += 1
                    accepted_local += 1

            chain[iteration] = current

        return chain, MCMCDiagnostics(
            acceptance_rate=accepted_total / total,
            local_acceptance_rate=accepted_local / local_total,
            global_acceptance_rate=(
                accepted_global / global_total if global_total else np.nan
            ),
        )

    @staticmethod
    def split_chains(chains: np.ndarray) -> np.ndarray:
        half = chains.shape[1] // 2
        return np.concatenate(
            [chains[:, :half, :], chains[:, -half:, :]], axis=0
        )

    @classmethod
    def split_rhat(cls, chains: np.ndarray) -> np.ndarray:
        split = cls.split_chains(chains)
        n_draws = split.shape[1]
        chain_means = split.mean(axis=1)
        within_variances = split.var(axis=1, ddof=1)
        within = within_variances.mean(axis=0)
        between = n_draws * chain_means.var(axis=0, ddof=1)
        variance_hat = ((n_draws - 1) / n_draws) * within + between / n_draws
        with np.errstate(divide="ignore", invalid="ignore"):
            rhat = np.sqrt(variance_hat / within)
        return np.where(np.isfinite(rhat), rhat, 1.0)

    @staticmethod
    def autocorrelation_fft(values: np.ndarray) -> np.ndarray:
        values = np.asarray(values, dtype=float)
        centered = values - values.mean()
        n = len(centered)
        variance = np.dot(centered, centered) / n
        if variance <= 0:
            output = np.zeros(n)
            output[0] = 1.0
            return output
        fft_size = 1 << (2 * n - 1).bit_length()
        spectrum = np.fft.rfft(centered, n=fft_size)
        autocovariance = np.fft.irfft(
            spectrum * np.conjugate(spectrum), n=fft_size
        )[:n]
        autocovariance /= np.arange(n, 0, -1)
        return autocovariance / autocovariance[0]

    @classmethod
    def effective_sample_size(cls, chains: np.ndarray) -> np.ndarray:
        n_chains, n_draws, n_parameters = chains.shape
        total_draws = n_chains * n_draws
        output = np.empty(n_parameters)
        for parameter in range(n_parameters):
            rho = np.vstack(
                [
                    cls.autocorrelation_fft(chains[c, :, parameter])
                    for c in range(n_chains)
                ]
            ).mean(axis=0)
            positive_sum = 0.0
            lag = 1
            while lag + 1 < len(rho):
                pair_sum = rho[lag] + rho[lag + 1]
                if pair_sum < 0:
                    break
                positive_sum += pair_sum
                lag += 2
            integrated_time = max(1.0, 1.0 + 2.0 * positive_sum)
            output[parameter] = min(total_draws, total_draws / integrated_time)
        return output

    def sample_all_chains(
        self,
        rule: str,
        judge_scores: np.ndarray,
        observed_eliminated: int,
        seed_parts: Sequence[int],
    ) -> Tuple[np.ndarray, List[MCMCDiagnostics]]:
        chains = []
        diagnostics = []
        for base_seed in self.seeds:
            seed = deterministic_seed([*seed_parts, base_seed, 909])
            chain, diagnostic = self.sample_chain(
                rule, judge_scores, observed_eliminated, seed
            )
            chains.append(chain)
            diagnostics.append(diagnostic)
        return np.stack(chains)[:, self.burn_in :, :], diagnostics


def summarize_case(
    case: SyntheticCase,
    rule: str,
    observed_eliminated: int,
    posterior_draws: np.ndarray,
    diagnostics: RejectionDiagnostics,
    rule_system: RuleSystem,
) -> Tuple[Dict[str, object], List[Dict[str, object]]]:
    posterior_mean = posterior_draws.mean(axis=0)
    ci_lower = np.percentile(posterior_draws, 2.5, axis=0)
    ci_upper = np.percentile(posterior_draws, 97.5, axis=0)
    ci_width = ci_upper - ci_lower
    error = posterior_mean - case.true_share
    covered = (case.true_share >= ci_lower) & (case.true_share <= ci_upper)
    point_eliminated = rule_system.point_elimination(
        rule, posterior_mean, case.judge_scores
    )
    true_top1 = int(np.argmax(case.true_share))
    posterior_top1 = int(np.argmax(posterior_mean))

    replication_row = {
        "Truth_Model": case.truth_model,
        "N_Contestants": case.n_contestants,
        "Rule": rule,
        "Replicate": case.replicate,
        "Observed_Eliminated_Index": observed_eliminated,
        "Posterior_Point_Eliminated_Index": point_eliminated,
        "MAE": float(np.mean(np.abs(error))),
        "Scaled_MAE": float(
            case.n_contestants * np.mean(np.abs(error))
        ),
        "Total_Variation": float(
            0.5 * np.sum(np.abs(error))
        ),
        "RMSE": float(np.sqrt(np.mean(error**2))),
        "Spearman": safe_spearman(case.true_share, posterior_mean),
        "Top1_Recovery": float(true_top1 == posterior_top1),
        "Top3_Overlap": top_k_overlap(case.true_share, posterior_mean),
        "Top3_Exact": top_k_exact(case.true_share, posterior_mean),
        "CI95_Coverage": float(np.mean(covered)),
        "Simultaneous_CI95_Coverage": float(np.all(covered)),
        "Mean_CI95_Width": float(np.mean(ci_width)),
        "Elimination_Reproduction": float(
            point_eliminated == observed_eliminated
        ),
        "Posterior_Draws": diagnostics.accepted_draws,
        "Proposed_Draws": diagnostics.proposed_draws,
        "Rejection_Acceptance_Rate": diagnostics.acceptance_rate,
        "Rejection_Batches": diagnostics.batches,
    }

    true_rank = stats.rankdata(-case.true_share, method="min")
    posterior_rank = stats.rankdata(-posterior_mean, method="min")
    parameter_rows: List[Dict[str, object]] = []
    for i in range(case.n_contestants):
        parameter_rows.append(
            {
                "Truth_Model": case.truth_model,
                "N_Contestants": case.n_contestants,
                "Rule": rule,
                "Replicate": case.replicate,
                "Contestant_Index": i,
                "Judge_Score": float(case.judge_scores[i]),
                "True_Share": float(case.true_share[i]),
                "Posterior_Mean": float(posterior_mean[i]),
                "Error": float(error[i]),
                "Absolute_Error": float(abs(error[i])),
                "CI95_Lower": float(ci_lower[i]),
                "CI95_Upper": float(ci_upper[i]),
                "CI95_Width": float(ci_width[i]),
                "Covered": bool(covered[i]),
                "True_Rank": float(true_rank[i]),
                "Posterior_Rank": float(posterior_rank[i]),
                "Is_True_Top1": bool(i == true_top1),
                "Is_Posterior_Top1": bool(i == posterior_top1),
                "Is_Observed_Eliminated": bool(i == observed_eliminated),
            }
        )
    return replication_row, parameter_rows


SUMMARY_METRICS = [
    "MAE",
    "Scaled_MAE",
    "Total_Variation",
    "RMSE",
    "Spearman",
    "Top1_Recovery",
    "Top3_Overlap",
    "Top3_Exact",
    "CI95_Coverage",
    "Simultaneous_CI95_Coverage",
    "Mean_CI95_Width",
    "Elimination_Reproduction",
    "Rejection_Acceptance_Rate",
]


def build_summary(replication_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for keys, group in replication_df.groupby(
        ["Truth_Model", "N_Contestants", "Rule"], sort=True
    ):
        row: Dict[str, object] = {
            "Truth_Model": keys[0],
            "N_Contestants": keys[1],
            "Rule": keys[2],
            "Replications": len(group),
        }
        for metric in SUMMARY_METRICS:
            values = pd.to_numeric(group[metric], errors="coerce").dropna()
            row[f"{metric}_Mean"] = float(values.mean())
            row[f"{metric}_SD"] = float(values.std(ddof=1))
            row[f"{metric}_MCSE"] = float(
                values.std(ddof=1) / math.sqrt(len(values))
            )
        rows.append(row)
    return pd.DataFrame(rows)


def save_checkpoint(
    replication_rows: List[Dict[str, object]],
    parameter_rows: List[Dict[str, object]],
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(replication_rows).to_csv(
        output_dir / "Simulation_Rejection_Replication_Results.csv",
        index=False,
        encoding="utf-8-sig",
    )
    pd.DataFrame(parameter_rows).to_csv(
        output_dir / "Simulation_Rejection_Parameter_Results.csv",
        index=False,
        encoding="utf-8-sig",
    )


def load_checkpoint(output_dir: Path):
    replication_path = output_dir / "Simulation_Rejection_Replication_Results.csv"
    parameter_path = output_dir / "Simulation_Rejection_Parameter_Results.csv"
    if not replication_path.exists():
        return [], [], set()
    replication_df = pd.read_csv(replication_path)
    parameter_df = (
        pd.read_csv(parameter_path)
        if parameter_path.exists()
        else pd.DataFrame()
    )
    completed = {
        (
            str(row.Truth_Model),
            int(row.N_Contestants),
            str(row.Rule),
            int(row.Replicate),
        )
        for row in replication_df.itertuples()
    }
    return (
        replication_df.to_dict("records"),
        parameter_df.to_dict("records"),
        completed,
    )


def run_rejection(args: argparse.Namespace) -> None:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if args.resume:
        replication_rows, parameter_rows, completed = load_checkpoint(output_dir)
    else:
        replication_rows, parameter_rows, completed = [], [], set()

    generator = SyntheticDataGenerator(
        args.simulation_seed,
        args.truth_alpha,
        args.softmax_sigma,
        args.judge_fan_correlation,
        args.judge_noise_sd,
    )
    rule_system = RuleSystem(args.lambda_judge)
    sampler = VectorizedRejectionSampler(
        args.prior_alpha,
        args.posterior_draws,
        args.batch_size,
        args.max_proposals,
        rule_system,
    )

    all_cases = [
        (truth_index, truth_model, n, replicate, rule_index, rule)
        for truth_index, truth_model in enumerate(args.truth_models)
        for n in args.n_values
        for replicate in range(1, args.replicates + 1)
        for rule_index, rule in enumerate(args.rules)
    ]
    remaining = [
        item
        for item in all_cases
        if (item[1], item[2], item[5], item[3]) not in completed
    ]

    print(
        f"Total cases={len(all_cases)}, completed={len(completed)}, "
        f"remaining={len(remaining)}"
    )
    since_checkpoint = 0

    try:
        for (
            truth_index,
            truth_model,
            n,
            replicate,
            rule_index,
            rule,
        ) in tqdm(remaining, desc="Rejection-sampling cases"):
            case = generator.generate(truth_model, n, replicate, truth_index)
            eliminated = rule_system.simulate_elimination(
                rule,
                case.true_share,
                case.judge_scores,
                np.random.default_rng(
                    deterministic_seed(
                        [
                            args.simulation_seed,
                            truth_index,
                            n,
                            replicate,
                            rule_index,
                            404,
                        ]
                    )
                ),
            )
            posterior_draws, diagnostics = sampler.sample(
                rule,
                case.judge_scores,
                eliminated,
                deterministic_seed(
                    [
                        args.simulation_seed,
                        truth_index,
                        n,
                        replicate,
                        rule_index,
                        505,
                    ]
                ),
            )
            replication_row, current_parameters = summarize_case(
                case,
                rule,
                eliminated,
                posterior_draws,
                diagnostics,
                rule_system,
            )
            replication_rows.append(replication_row)
            parameter_rows.extend(current_parameters)
            since_checkpoint += 1

            if since_checkpoint >= args.checkpoint_every:
                save_checkpoint(replication_rows, parameter_rows, output_dir)
                since_checkpoint = 0
    finally:
        save_checkpoint(replication_rows, parameter_rows, output_dir)

    replication_df = pd.DataFrame(replication_rows)
    summary = build_summary(replication_df)
    main_columns = [
        "Truth_Model",
        "N_Contestants",
        "Rule",
        "Replications",
        "MAE_Mean",
        "Scaled_MAE_Mean",
        "Total_Variation_Mean",
        "RMSE_Mean",
        "Spearman_Mean",
        "Top1_Recovery_Mean",
        "Top3_Overlap_Mean",
        "CI95_Coverage_Mean",
        "Mean_CI95_Width_Mean",
        "Elimination_Reproduction_Mean",
        "Rejection_Acceptance_Rate_Mean",
    ]
    summary.to_csv(
        output_dir / "Simulation_Rejection_Summary_By_Scenario.csv",
        index=False,
        encoding="utf-8-sig",
    )
    summary[main_columns].to_csv(
        output_dir / "Simulation_Rejection_Main_Table.csv",
        index=False,
        encoding="utf-8-sig",
    )
    print("\nRejection-sampling experiment complete.")


def choose_validation_replicates(args: argparse.Namespace):
    selected: Dict[Tuple[str, int, str], List[int]] = {}
    for truth_index, truth_model in enumerate(args.truth_models):
        for n in args.n_values:
            for rule_index, rule in enumerate(args.rules):
                rng = np.random.default_rng(
                    deterministic_seed(
                        [args.simulation_seed, truth_index, n, rule_index, 707]
                    )
                )
                count = min(args.validation_per_scenario, args.replicates)
                selected[(truth_model, n, rule)] = np.sort(
                    rng.choice(
                        np.arange(1, args.replicates + 1),
                        size=count,
                        replace=False,
                    )
                ).tolist()
    return selected


def run_validation(args: argparse.Namespace) -> None:
    output_dir = Path(args.output_dir)
    parameter_path = output_dir / "Simulation_Rejection_Parameter_Results.csv"
    if not parameter_path.exists():
        raise FileNotFoundError(
            "Run --mode rejection first; rejection parameter results are missing."
        )

    rejection_parameters = pd.read_csv(parameter_path)
    generator = SyntheticDataGenerator(
        args.simulation_seed,
        args.truth_alpha,
        args.softmax_sigma,
        args.judge_fan_correlation,
        args.judge_noise_sd,
    )
    rule_system = RuleSystem(args.lambda_judge)
    selected = choose_validation_replicates(args)
    stages = [
        (args.validation_iter_stage1, args.validation_burn_stage1),
        (args.validation_iter_stage2, args.validation_burn_stage2),
        (args.validation_iter_stage3, args.validation_burn_stage3),
    ]

    cases = [
        (truth_index, truth_model, n, rule_index, rule, replicate)
        for truth_index, truth_model in enumerate(args.truth_models)
        for n in args.n_values
        for rule_index, rule in enumerate(args.rules)
        for replicate in selected[(truth_model, n, rule)]
    ]

    rows = []
    for truth_index, truth_model, n, rule_index, rule, replicate in tqdm(
        cases, desc="MCMC validation cases"
    ):
        case = generator.generate(truth_model, n, replicate, truth_index)
        eliminated = rule_system.simulate_elimination(
            rule,
            case.true_share,
            case.judge_scores,
            np.random.default_rng(
                deterministic_seed(
                    [
                        args.simulation_seed,
                        truth_index,
                        n,
                        replicate,
                        rule_index,
                        404,
                    ]
                )
            ),
        )

        rejection_rows = rejection_parameters[
            (rejection_parameters["Truth_Model"] == truth_model)
            & (rejection_parameters["N_Contestants"] == n)
            & (rejection_parameters["Rule"] == rule)
            & (rejection_parameters["Replicate"] == replicate)
        ].sort_values("Contestant_Index")
        if len(rejection_rows) != n:
            raise RuntimeError("Missing rejection results for a validation case.")

        final_retained = final_diagnostics = final_rhat = final_ess = None
        final_stage = None

        for stage_number, (n_iter, burn_in) in enumerate(stages, start=1):
            mcmc = MixedMCMCSampler(
                args.prior_alpha,
                n_iter,
                burn_in,
                args.seeds,
                args.local_steps,
                args.global_probability,
                rule_system,
            )
            retained, diagnostics = mcmc.sample_all_chains(
                rule,
                case.judge_scores,
                eliminated,
                [
                    args.simulation_seed,
                    truth_index,
                    n,
                    replicate,
                    rule_index,
                    stage_number,
                ],
            )
            rhat = mcmc.split_rhat(retained)
            ess = mcmc.effective_sample_size(retained)
            final_retained = retained
            final_diagnostics = diagnostics
            final_rhat = rhat
            final_ess = ess
            final_stage = stage_number
            if np.max(rhat) <= 1.01 and np.min(ess) >= 400:
                break

        assert final_retained is not None
        pooled = final_retained.reshape(-1, n)
        mcmc_mean = pooled.mean(axis=0)
        mcmc_lower = np.percentile(pooled, 2.5, axis=0)
        mcmc_upper = np.percentile(pooled, 97.5, axis=0)
        rejection_mean = rejection_rows["Posterior_Mean"].to_numpy(float)
        rejection_lower = rejection_rows["CI95_Lower"].to_numpy(float)
        rejection_upper = rejection_rows["CI95_Upper"].to_numpy(float)

        rows.append(
            {
                "Truth_Model": truth_model,
                "N_Contestants": n,
                "Rule": rule,
                "Replicate": replicate,
                "MCMC_Stage_Used": final_stage,
                "MCMC_Iterations": stages[final_stage - 1][0],
                "MCMC_Burn_In": stages[final_stage - 1][1],
                "Posterior_Mean_MAD": float(
                    np.mean(np.abs(mcmc_mean - rejection_mean))
                ),
                "Posterior_Mean_Max_Abs_Difference": float(
                    np.max(np.abs(mcmc_mean - rejection_mean))
                ),
                "Posterior_Mean_Spearman": safe_spearman(
                    mcmc_mean, rejection_mean
                ),
                "CI_Lower_MAD": float(
                    np.mean(np.abs(mcmc_lower - rejection_lower))
                ),
                "CI_Upper_MAD": float(
                    np.mean(np.abs(mcmc_upper - rejection_upper))
                ),
                "MCMC_Rhat_Max": float(np.max(final_rhat)),
                "MCMC_ESS_Min": float(np.min(final_ess)),
                "MCMC_Acceptance_Rate_Mean": float(
                    np.mean([d.acceptance_rate for d in final_diagnostics])
                ),
                "MCMC_Convergence_Passed": bool(
                    np.max(final_rhat) <= 1.01 and np.min(final_ess) >= 400
                ),
            }
        )

    validation = pd.DataFrame(rows)
    validation.to_csv(
        output_dir / "Simulation_Sampler_Agreement_Validation.csv",
        index=False,
        encoding="utf-8-sig",
    )
    validation.groupby(
        ["Truth_Model", "N_Contestants", "Rule"], sort=True
    ).agg(
        Cases=("Replicate", "count"),
        Posterior_Mean_MAD_Mean=("Posterior_Mean_MAD", "mean"),
        Posterior_Mean_MAD_Max=("Posterior_Mean_MAD", "max"),
        Posterior_Mean_Spearman_Mean=("Posterior_Mean_Spearman", "mean"),
        CI_Lower_MAD_Mean=("CI_Lower_MAD", "mean"),
        CI_Upper_MAD_Mean=("CI_Upper_MAD", "mean"),
        MCMC_Rhat_Max=("MCMC_Rhat_Max", "max"),
        MCMC_ESS_Min=("MCMC_ESS_Min", "min"),
        Convergence_Pass_Rate=("MCMC_Convergence_Passed", "mean"),
    ).reset_index().to_csv(
        output_dir / "Simulation_Sampler_Agreement_Summary.csv",
        index=False,
        encoding="utf-8-sig",
    )
    print("\nMCMC agreement validation complete.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Efficient synthetic recovery study using vectorized rejection "
            "sampling with optional mixed-MCMC agreement validation."
        )
    )
    parser.add_argument(
        "--mode", choices=["rejection", "validation", "all"], default="rejection"
    )
    parser.add_argument(
        "--output-dir", default="simulation_rejection_final"
    )
    parser.add_argument("--n-values", type=int, nargs="+", default=[8, 10, 12])
    parser.add_argument(
        "--rules",
        nargs="+",
        choices=["rank", "percentage", "judges_save"],
        default=["rank", "percentage", "judges_save"],
    )
    parser.add_argument(
        "--truth-models",
        nargs="+",
        choices=["dirichlet", "softmax_longtail"],
        default=["dirichlet", "softmax_longtail"],
    )
    parser.add_argument("--replicates", type=int, default=100)

    parser.add_argument("--posterior-draws", type=int, default=4000)
    parser.add_argument("--batch-size", type=int, default=50_000)
    parser.add_argument("--max-proposals", type=int, default=5_000_000)
    parser.add_argument("--checkpoint-every", type=int, default=20)
    parser.add_argument("--resume", action="store_true")

    parser.add_argument("--prior-alpha", type=float, default=0.5)
    parser.add_argument("--truth-alpha", type=float, default=0.5)
    parser.add_argument("--softmax-sigma", type=float, default=1.5)
    parser.add_argument("--judge-fan-correlation", type=float, default=0.3)
    parser.add_argument("--judge-noise-sd", type=float, default=1.5)
    parser.add_argument("--lambda-judge", type=float, default=2.0)
    parser.add_argument("--simulation-seed", type=int, default=314159)

    parser.add_argument("--validation-per-scenario", type=int, default=3)
    parser.add_argument(
        "--seeds", type=int, nargs="+", default=[2026, 2027, 2028, 2029]
    )
    parser.add_argument("--local-steps", type=int, default=5)
    parser.add_argument("--global-probability", type=float, default=0.05)
    parser.add_argument("--validation-iter-stage1", type=int, default=3000)
    parser.add_argument("--validation-burn-stage1", type=int, default=500)
    parser.add_argument("--validation-iter-stage2", type=int, default=8000)
    parser.add_argument("--validation-burn-stage2", type=int, default=1500)
    parser.add_argument("--validation-iter-stage3", type=int, default=15000)
    parser.add_argument("--validation-burn-stage3", type=int, default=3000)
    return parser.parse_args()


def write_config(args: argparse.Namespace) -> None:
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    config = vars(args).copy()
    config["method_note"] = (
        "Full simulation uses vectorized rejection sampling from the "
        "Dirichlet prior. Because the rule-induced likelihood lies in [0,1], "
        "accepting a prior draw with probability equal to its likelihood "
        "produces independent draws from the same posterior target used by "
        "the empirical mixed-MCMC analysis. A small subset is checked by "
        "adaptive mixed-MCMC validation."
    )
    (output_dir / "Simulation_Rejection_Run_Config.json").write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> None:
    args = parse_args()
    write_config(args)
    if args.mode in {"rejection", "all"}:
        run_rejection(args)
    if args.mode in {"validation", "all"}:
        run_validation(args)


if __name__ == "__main__":
    main()
