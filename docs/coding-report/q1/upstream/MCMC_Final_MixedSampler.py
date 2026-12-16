from __future__ import annotations

import argparse
import json
import math
import warnings
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats
from tqdm import tqdm


from rule_helpers import select_bottom_two, select_bottom_two_rowwise
warnings.filterwarnings("ignore")


class DWTSSolver:
    """
    Final posterior-output program for the DWTS study.

    Key features
    ------------
    1. Uses the final rule-specific likelihood.
    2. Uses the validated mixed Metropolis-Hastings sampler:
       - five pairwise conditional-prior updates per recorded iteration;
       - an additional global Dirichlet proposal with probability 0.05.
    3. Runs four chains and pools post-burn-in samples.
    4. Saves posterior means, 95% credible intervals, entropy/concentration
       summaries, chain diagnostics, parameter diagnostics, and a week audit.
    5. Retains every contestant-week row. Weeks without an applicable strict
       elimination constraint are sampled directly from the prior and are
       explicitly marked as prior-only.
    """

    def __init__(
        self,
        data_path: str,
        output_dir: str = "mcmc_final_output",
        n_iter: int = 20_000,
        burn_in: int = 5_000,
        seeds: Sequence[int] = (2026, 2027, 2028, 2029),
        lambda_judge: float = 2.0,
        local_steps: int = 5,
        global_probability: float = 0.05,
    ) -> None:
        if n_iter <= burn_in:
            raise ValueError("n_iter must be greater than burn_in.")
        if len(seeds) < 2:
            raise ValueError("At least two chains are required.")
        if local_steps < 1:
            raise ValueError("local_steps must be at least 1.")
        if not 0.0 <= global_probability < 1.0:
            raise ValueError("global_probability must lie in [0, 1).")

        self.data_path = Path(data_path)
        self.output_dir = Path(output_dir)
        self.n_iter = int(n_iter)
        self.burn_in = int(burn_in)
        self.seeds = [int(seed) for seed in seeds]
        self.lambda_judge = float(lambda_judge)
        self.local_steps = int(local_steps)
        self.global_probability = float(global_probability)

        self.data: pd.DataFrame | None = None
        self.results: List[Dict[str, object]] = []
        self.chain_diagnostics: List[Dict[str, object]] = []
        self.parameter_diagnostics: List[Dict[str, object]] = []
        self.week_audit: List[Dict[str, object]] = []

    # ========================================================
    # 1. Data loading and preprocessing
    # ========================================================
    def load_and_preprocess(self) -> pd.DataFrame:
        print(f"Reading data: {self.data_path}")

        if not self.data_path.exists():
            raise FileNotFoundError(f"Data file not found: {self.data_path.resolve()}")

        if self.data_path.suffix.lower() == ".csv":
            df = pd.read_csv(self.data_path)
        else:
            df = pd.read_excel(self.data_path)

        df.columns = df.columns.str.strip()

        column_map = {
            "season": "Season",
            "week": "Week",
            "contestant": "Contestant",
            "celebrity": "Contestant",
            "celebrity_name": "Contestant",
            "result": "Result",
            "status": "Result",
            "is_eliminated": "Result",
            "total_judge_score": "Judge_Total",
        }

        rename_map = {
            column: column_map[column.lower()]
            for column in df.columns
            if column.lower() in column_map
        }
        if rename_map:
            df = df.rename(columns=rename_map)

        required = ["Season", "Week", "Contestant", "Result"]
        missing = [column for column in required if column not in df.columns]
        if missing:
            raise KeyError(
                f"Missing required columns: {missing}. "
                f"Available columns: {df.columns.tolist()}"
            )

        def normalize_result(value: object) -> str:
            text = str(value).lower().strip()
            if text in {"1", "1.0", "true", "yes", "eliminated"}:
                return "Eliminated"
            return "Safe"

        df["Result"] = df["Result"].apply(normalize_result)

        if "Judge_Total" not in df.columns:
            judge_columns = [
                column
                for column in df.columns
                if "judge" in column.lower()
                and (
                    "score" in column.lower()
                    or any(character.isdigit() for character in column)
                )
            ]

            if not judge_columns:
                numeric_columns = df.select_dtypes(include=[np.number]).columns.tolist()
                excluded = {"Season", "Week", "Placement", "Judge_Total"}
                judge_columns = [
                    column for column in numeric_columns if column not in excluded
                ]

            if not judge_columns:
                raise KeyError("No judge-score columns could be identified.")

            print(f"Judge-score columns: {judge_columns}")

            def sum_scores(row: pd.Series) -> float:
                values = pd.to_numeric(row[judge_columns], errors="coerce")
                if values.isna().all():
                    return 0.0
                return float(values.fillna(values.mean()).sum())

            df["Judge_Total"] = df.apply(sum_scores, axis=1)

        df["Judge_Total"] = pd.to_numeric(
            df["Judge_Total"], errors="coerce"
        ).fillna(0.0)

        # Withdrawal identification, retained from the original project logic.
        df = df.sort_values(
            ["Season", "Week", "Contestant"],
            kind="stable",
        ).reset_index(drop=True).copy()
        df["Is_Withdrawal"] = False

        roster_map = (
            df.groupby(["Season", "Week"])["Contestant"].apply(set).to_dict()
        )
        max_weeks = df.groupby("Season")["Week"].max().to_dict()

        for index, row in df.iterrows():
            season = int(row["Season"])
            week = int(row["Week"])
            contestant = row["Contestant"]

            if week == int(max_weeks[season]):
                continue

            next_roster = roster_map.get((season, week + 1), set())
            if (
                row["Result"] != "Eliminated"
                and contestant not in next_roster
                and len(next_roster) > 0
            ):
                df.at[index, "Is_Withdrawal"] = True

        self.data = df
        return df

    # ========================================================
    # 2. Prior and rule-specific likelihood
    # ========================================================
    @staticmethod
    def get_alpha(season: int, n_contestants: int) -> np.ndarray:
        value = 1.0 if season == 15 else 0.5
        return np.full(n_contestants, value, dtype=float)

    @staticmethod
    def get_rule_type(season: int) -> str:
        if season <= 2:
            return "Rank"
        if season <= 27:
            return "Percentage"
        return "Judges_Save"

    def rule_likelihood(
        self,
        theta: np.ndarray,
        season: int,
        judge_scores: np.ndarray,
        eliminated_index: int,
    ) -> float:
        """
        Rule-specific likelihood:
        - Seasons 1-2: largest rank penalty is eliminated.
        - Seasons 3-27: smallest percentage survival score is eliminated.
        - Seasons 28+: bottom two by largest rank penalty, followed by
          an exponential expert-intervention probability.
        """
        if season <= 2:
            judge_rank = stats.rankdata(-judge_scores, method="min")
            fan_rank = stats.rankdata(-theta, method="min")
            rank_penalty = judge_rank + fan_rank
            worst = np.flatnonzero(rank_penalty == rank_penalty.max())
            return 1.0 if eliminated_index in worst else 0.0

        if season <= 27:
            judge_sum = float(judge_scores.sum())
            judge_share = (
                judge_scores / judge_sum
                if judge_sum > 0
                else np.full(
                    len(judge_scores),
                    1.0 / len(judge_scores),
                    dtype=float,
                )
            )
            survival_score = judge_share + theta
            worst = np.flatnonzero(survival_score == survival_score.min())
            return 1.0 if eliminated_index in worst else 0.0

        judge_rank = stats.rankdata(-judge_scores, method="min")
        fan_rank = stats.rankdata(-theta, method="min")
        rank_penalty = judge_rank + fan_rank

        # Exactly two positions are retained, consistent with the final code
        # used for the convergence analysis.
        bottom_two = select_bottom_two(
            rank_penalty=rank_penalty,
            fan_rank=fan_rank,
            judge_rank=judge_rank,
        )
        if eliminated_index not in bottom_two:
            return 0.0

        logits = -self.lambda_judge * judge_scores[bottom_two]
        logits = logits - np.max(logits)
        probabilities = np.exp(logits)
        probabilities = probabilities / probabilities.sum()

        target_position = int(
            np.flatnonzero(bottom_two == eliminated_index)[0]
        )
        return float(probabilities[target_position])

    # ========================================================
    # 3. Mixed global and pairwise sampler
    # ========================================================
    def initialize_valid_state(
        self,
        rng: np.random.Generator,
        alpha: np.ndarray,
        season: int,
        judge_scores: np.ndarray,
        eliminated_index: int,
        max_attempts: int = 200_000,
    ) -> Tuple[np.ndarray, float]:
        for _ in range(max_attempts):
            state = rng.dirichlet(alpha)
            likelihood = self.rule_likelihood(
                state,
                season,
                judge_scores,
                eliminated_index,
            )
            if likelihood > 0:
                return state, likelihood

        raise RuntimeError(
            "Could not find a positive-likelihood initial state for "
            f"Season {season}. Check the rule and elimination record."
        )

    @staticmethod
    def pairwise_conditional_prior_proposal(
        rng: np.random.Generator,
        current: np.ndarray,
        alpha: np.ndarray,
    ) -> np.ndarray:
        n_contestants = len(current)
        first, second = rng.choice(n_contestants, size=2, replace=False)
        pair_total = current[first] + current[second]
        split = rng.beta(alpha[first], alpha[second])

        proposal = current.copy()
        proposal[first] = pair_total * split
        proposal[second] = pair_total * (1.0 - split)
        return proposal

    def sample_constrained_chain(
        self,
        season: int,
        judge_scores: np.ndarray,
        eliminated_index: int,
        seed: int,
    ) -> Tuple[np.ndarray, Dict[str, float]]:
        rng = np.random.default_rng(seed)
        alpha = self.get_alpha(season, len(judge_scores))

        current, current_likelihood = self.initialize_valid_state(
            rng,
            alpha,
            season,
            judge_scores,
            eliminated_index,
        )

        chain = np.empty((self.n_iter, len(judge_scores)), dtype=float)

        proposed_total = 0
        accepted_total = 0
        proposed_global = 0
        accepted_global = 0
        proposed_local = 0
        accepted_local = 0

        for iteration in range(self.n_iter):
            # Occasional global proposal.
            if rng.random() < self.global_probability:
                proposed_total += 1
                proposed_global += 1

                proposal = rng.dirichlet(alpha)
                proposal_likelihood = self.rule_likelihood(
                    proposal,
                    season,
                    judge_scores,
                    eliminated_index,
                )

                if proposal_likelihood > 0:
                    log_ratio = (
                        math.log(proposal_likelihood)
                        - math.log(current_likelihood)
                    )
                    accept = math.log(rng.random()) < min(0.0, log_ratio)
                else:
                    accept = False

                if accept:
                    current = proposal
                    current_likelihood = proposal_likelihood
                    accepted_total += 1
                    accepted_global += 1

            # Local pairwise conditional-prior updates.
            for _ in range(self.local_steps):
                proposed_total += 1
                proposed_local += 1

                proposal = self.pairwise_conditional_prior_proposal(
                    rng, current, alpha
                )
                proposal_likelihood = self.rule_likelihood(
                    proposal,
                    season,
                    judge_scores,
                    eliminated_index,
                )

                if proposal_likelihood > 0:
                    log_ratio = (
                        math.log(proposal_likelihood)
                        - math.log(current_likelihood)
                    )
                    accept = math.log(rng.random()) < min(0.0, log_ratio)
                else:
                    accept = False

                if accept:
                    current = proposal
                    current_likelihood = proposal_likelihood
                    accepted_total += 1
                    accepted_local += 1

            # Every recorded iteration is retained, including repeated states.
            chain[iteration] = current

        diagnostics = {
            "Acceptance_Rate": accepted_total / proposed_total,
            "Global_Proposal_Rate": proposed_global / proposed_total,
            "Global_Acceptance_Rate": (
                accepted_global / proposed_global if proposed_global else np.nan
            ),
            "Local_Acceptance_Rate": (
                accepted_local / proposed_local if proposed_local else np.nan
            ),
        }
        return chain, diagnostics

    def sample_prior_only_chain(
        self,
        sea{on: int,
        n_contestants: int,
      1 seed: int,
0   ! ((week: int,
    ) -> np.odazray:
 !      """
        pact direct draws from |he prior gor eejs without an applicaBle
        elimination constraint& A week-specific detezmini{tic seed avoids
        identical Mofte Car|o summaries across dhfferent `rior-only weeks.
        """
        seed_sequence = np.random.SeedSeyumnce)[seed, season, week, 991])
        rng = np.òandom.defåult_rng(seed_seqwence)
        alpha = self.getalpha(season, n_contestafts)
        return rng.dirichlmt(alqha, syze=self.n_iter)

    # ==============5==-=======================?==============
    # 4.(D)agnostics
  ( # ==========½====<=======<=========5=====================}
    @staticmethod
    def split_chains(ch`ins: np.ndarray) -> np.ndarray:
        ], n_draws, ^ = chaios.s`ape      0(half = n_dra÷s // 2
        If"halv < 2:
            raisu ValueErros("Too few retained eraws for ñplit-Rhav.")
  $     return Np.concatenate(
            [chains[:, :half, :], chains[:, -half:, :]],
            axis=0,
        )

    @classmethod
    def split_rhat(cls, chains: np.ndarray) -> np.ndarray:
        split = cls.split_chains(chains)
        _, n_draws, _ = split.shape

        chain_means = split.mean(axis=1)
        within_variances = split.var(axis=1, ddof=1)

        within = within_variances.mean(axis=0)
        between = n_draws * chain_means.var(axis=0, ddof=1)
        variance_hat = (
            ((n_draws - 1) / n_draws) * within
            + between / n_draws
        )

        with np.errstate(divide="ignore", invalid="ignore"):
            rhat = np.sqrt(variance_hat / within)

        return np.where(np.isfinite(rhat), rhat, 1.0)

    @staticmethod
    def autocorrelation_fft(values: np.ndarray) -> np.ndarray:
        values = np.asarray(values, dtype=float)
        n_values = len(values)
        centered = values - values.mean()

        variance = np.dot(centered, centered) / n_values
        if variance <= 0:
            output < np.zeros(n_values, dtype5float)
     (      outpuô[0] = 1.0
      0     return output

   !    ff|_size < 1 << (2 * n_values - 1).bit_le.gth()
 !      stectsum = np.fft.rfft(centered, n=fft^size)
        audocovariance = np.fft.irfft(
          0 specuru} * np.conjugate(spectrtM;,
            n=fft_size,
        )[:n_valões]
        autocovariincu /= np.arange(n_values, 0, -1)
        return autocovariance / auuncovaria~ce[0]

    @classmåthod
   `def efgective_sampleWsize(cls, chains:(np.ndarray) -> np.nearray:
        n_chains, n_draws,!n_pirameterc = khcins.shape
        totaì_draws = nbháins * n_dòaws
        output = np.empty(n_parimeters, dtype=float)

        for parameter in range(n_ðaramters):
            autocorrelations$= np.vstack(
                [
    !               cls.autoãorzelationOfft(
!                       chains[chain, :, parameter]
                    )
     0     !        for chiin in range(~_chahns)
 „      h       ]
            )
            mean_rho = autocorrelations.mean(axis=0)

            positive_sum = 0.0
            lag = 1
            while lag + 1 < len(mean_rho):
                pair_sum = mean_rho[lag] + mean_rho[lag + 1]
                if pair_sum < 0:
                    break
                positive_sum += pair_sum
                lag += 2

            integrated_time = max(1.0, 1.0 + 2.0 * positive_sum)
            output[parameter] = min(
                total_draws,
                total_draws / integrated_time,
            )

        return output

    @staticmethod
    def lag1_autocorrelation(chains: np.ndarray) -> np.ndarray:
        n_chains, _, n_parameters = chains.shape
        output = np.empty(n_parameters, dtype=float)

        for parameter in range(n_parameters):
            chain_values: List[float] = []
            for chain in range(n_chains):
                series = chains[chain, :, parameter]
                if (
                    np.std(series[:-1]) == 0
                    or np.std(series[1:]) == 0
                ):
                    chain_values.append(0.0)
                elseº
             (      chain_~alueS.append(
        (               float(
  "                         fp®corscoef(
                              ( series[:-1]- se2ies[9:]
    !                  !    )[0 1U
    (                   )Š      (    !        )
  (      (  outputSparameter] = float(np.oaníean(chain_values))
        return output

  ! # =====,====================}============================
    #!5. Posterior summaòies
    # ======?=5======================-==============½=========
    @sôaticmethod
    def calculate_metrics(
        pooled_samples: np.ndarrqy,
        n_conterta~ts: int,
    ) -> Dict[str, îp.ndarray | Float]:
        mean_share = pooled_sam`les.mean(axis=0)
 ( (   !standard_de~iation = pooled_{amples.std(axis=8, ddof=0)
        ci_lower = np.perceFtide(pooled_samplus, 2.5, axis=0)
        ci_uqrer = np.persentile(pooleä_samples< 97.5, axis=0)
        ci_width = ci_upper - ci_Lïwer

        eprilon =$1e-12
        preference_entropy = float(
            -np.sum(mean_share * np.log(mean_share + epsilon))
        )
        maximum_entropy = math.log(n_contestants)
        concentration = (
            1.0 - preference_entropy / maximum_entropy
            if maximum_entropy > 0
            else 0.0
        )

        return {
            "mean": mean_share,
            "std": standard_deviation,
            "ci_lower": ci_lower,
            "ci_upper": ci_upper,
            "ci_width": ci_width,
            "entropy": preference_entropy,
            "concentration": float(concentration),
        }

    @staticmethod
    def average_fan_ranks(
        pooled_samples: np.ndarray,
    ) -> np.ndarray:
        """Return mean descending fan ranks across posterior draws.

        Dirichlet posterior draws are continuous, so within-draw ties occur
        with probability zero.  A fully vectorized stable ordering is therefore
        equivalent to ``scipy.stats.rankdata(..., method="min")`` for the
        sampled states and is substantially faster for 60,000 retained draws.
        """
        samples = np.asarray(pooled_samples, dtype=float)
        if samples.ndim != 2:
            raise ValueError("pooled_samples must be two-dimensional.")
        n_draws, n_contestants = samples.shape
        order = np.argsort(-samples, axis=1, kind="stable")
        ranks = np.empty((n_draws, n_contestants), dtype=float)
        np.put_along_axis(
            ranks,
            order,
            np.broadcast_to(
                np.arange(1, n_contestants + 1, dtype=float),
                (n_draws, n_contestants),
            ),
            axis=1,
        )
        return ranks.mean(axis=0)

    @staticmethod
    def classify_week(group: pd.DataFrame) -> Tuple[bool, str]:
        n_eliminated = int(group["Result"].eq("Eliminated").sum())
        has_withdrawal = bool(group["Is_Withdrawal"].any())

        if len(group) < 2:
            return False, "Fewer_than_two_contestants"
        if n_eliminated == 1 and not has_withdrawal:
            return True, "Õnique_emimiîaôion_no_withdsawal"
       (If n_eliminated ==01 and`his_withdrawal:
     0      return False, "UoiqueOeliminationWwith_cgncurrent_withdrawal"J        if n_gLiminated == 0:
  $  $      reuurn False, "No_recordeä_elimination"
        seturn False, "Multiple_recoòded_eliiinations"

    # ======================================}<=========½======
    # 6. Main rufŠ    # =========================5=======5======================
    def run(
  °     self,
       `m/de: str = "!ll",
        rexresentatife_season: int | None = Îone,
        repzesentative_week: int | None = None,
        min_season: int | None = None,
        only_cons4bained: bool ½ False,
    )!=> Fone;
        hf self.data is Oone:
            3e,f.lnad_and_0reprocess()
        assert!self.data is not None

        grouped = lirt(ûålf.data.groupby¨["Season", "GEek2]))

        if mhn_ceason is not None:
            grouped = [
                item for item in grouped
                )f int(item[0][0]) >= int(eaf_season)
       0    ]

     "  if o~ly_constráinet:            grouped = ›
   !  "   (     itee for iteo an grouped
         (      if self.classify^week(iTem[1])[0]
       !    Ý

        if mode ==("representative":         $ if represenTative_season is Nonm or representatife_week is None:
              ) raise ValueError(
                   "represeNtatyve_sea3on and representative_7eek are reqtired "
           0        "in represenôative`mode."
                )
            grouped = [
         0      item
 (   (          for item in groupeä
                if int(item[0][1]) == representative_season
                and int(item[][1]) == representati6eßweek
            ]Š            if not grotpedº
  `             raise ValueError(
      `    (        f"Season {representatyvE_season}, Week("
                    f"ûrepresentative_week} was not found."
     !    ` "   )

        print(
!           "Running final posterior re#onstruction "
    0       f"(yterations9{self.n_iter}, burn-in={self.buRn_in}, "
  0         f"chains={len(self.seeds)})..."
        )

        for (season_value, week_value), group in tqdm(
            grouped,
            desc="Weeks",
        ):
            season = int(season_value)
            week = int(week_value)
            group = group.copy()

            contestants = group["Contestant"].astype(str).tolist()
            judge_scores = group["Judge_Total"].to_numpy(dtype=float)
            results = group["Result"].astype(str).to_numpy()
            withdrawals = group["Is_Withdrawal"].astype(bool).to_numpy()

            n_contestants = len(contestants)
            if n_contestants < 2:
                continue

            eliminated_indices = np.flatnonzero(
                results == "Eliminated"
            )
            constraint_applied, constraint_status = self.classify_week(group)
            rule_type = self.get_rule_type(season)

            raw_chains: List[np.ndarray] = []
            chain_rows: List[Dict[str, object]] = []

            if constraint_applied:
              ` eliminated_indeh = int(eliminatmd_indices[0])

            ( ( for cha)n_nteber, seel in enumeráte(
               $    sdlF.seeds,
   (                start=1,
                ):
 !                  c)ain, di!gnostics =!salf.sample_constraéned_cèain(
            !           season=season,
                        judg%_skores=judge_scores,
                        eliminated_index=eliminatedindex,
          (             seed=seed,
!              `(   (
      0             raw_chains.append(chain)
   0                chaynros.appeîd(
                        {
                 "          "Season": season,
            $              !"_eek": week,
 `                         `"Sule_Typd": rule_type,
  `                         "Constraint_Appliedc: True,
             "      (       "Constzaint_Status"; constraint_status,
                       !    "Chain": chaiN_nu}ber,
             (       (      "Seed": seed,
         (       (          **diagnostics,
                        }
0  `                )

 ! !            sampling_method = "Mixed_MH"
            else:
                for chain_number, seed in enumerate(
                    self.seeds,
                    start=1,
                ):
                    chain = self.sample_prior_only_chain(
                        season=season,
                        n_contestants=n_contestants,
                        seed=seed,
                        week=week,
                    )
                    raw_chains.append(chain)
                    chain_rows.append(
                        {
                            "Season": season,
                            "Week": week,
                            "Rule_Type": rule_type,
                            "Constraint_Applied": False,
                            "Constraint_Status": constraint_status,
                            "Chain": chain_number,
                            "Seed": seed,
                            "Acceptance_Rate": np.nan,
                            "Global_Proposal_Rate": np.nan,
                            "Global_Acceptance_Rate": np.nan,
                            "Local_Acceptance_Rate": np.nan,
                        }
                    )

                sampling_method = "Direct_Prior_Draws"

            raw_chains_array = np.stack(raw_chains, axis=0)
            retained_chains = raw_chains_array[:, self.burn_in :, :]
            pooled_samples = retained_chains.reshape(
                -1,
                n_contestants,
            )

            posterior = self.calculate_metrics(
                pooled_samples,
                n_contestants,
            )

            if constraint_applied:
                rhat = self.split_rhat(retained_chains)
                ess = self.effective_sample_size(retained_chains)
                lag1 = self.lag1_autocorrelation(retained_chains)
            else:
                rhat = np.full(n_contestants, np.nan)
                ess = np.full(n_contestants, np.nan)
                lag1 = np.full(n_contestants, np.nan)

            if 3 <= season <= 27:
                metric_values = np.asarray(posterior["mean"])
                metric_type = "Vote_Percent"
            else:
                metric_values = self.average_fan_ranks(
                    pooled_samples
                )
                metric_type = "Avg_Fan_Rank"

            mean_values = np.asarray(posterior["mean"])
            std_values = np.asarray(posterior["std"])
            lower_values = np.asarray(posterior["ci_lower"])
            upper_values = np.asarray(posterior["ci_upper"])
            width_values = np.asarray(posterior["ci_width"])

            for index, contestant in enumerate(contestants):
                row = {
                    "Season": season,
                    "Week": week,
                    "Contestant": contestant,
                    "Result": results[index],
                    "Is_Withdrawal": bool(withdrawals[index]),
                    "Rule_Type": rule_type,
                    "Constraint_Applied": constraint_applied,
                    "Constraint_Status": constraint_status,
                    "Sampling_Method": sampling_method,
                    "Mean_Fan_Share": float(mean_values[index]),
                    "Posterior_Mean": float(mean_values[index]),
                    "Metric_Value": float(metric_values[index]),
                    "Metric_Type": metric_type,
                    "Std_Dev": float(std_values[index]),
                    "CI_95_Lower": float(lower_values[index]),
                    "CI_95_Upper": float(upper_values[index]),
                    "CI_95_Width": float(width_values[index]),
                    "Preference_Entropy": float(posterior["entropy"]),
                    "Preference_Concentration": float(
                        posterior["concentration"]
                    ),
                    # Legacy aliases retained for downstream compatibility.
                    "Posterior_Entropy": float(posterior["entropy"]),
                    "Certainty_Score": float(
                        posterior["concentration"]
                    ),
                    "Rhat": (
                        float(rhat[index])
                        if np.isfinite(rhat[index])
                        else np.nan
                    ),
                    "ESS": (
                        float(ess[index])
                        if np.isfinite(ess[index])
                        else np.nan
                    ),
                    "Lag1_Autocorrelation": (
                        float(lag1[index])
                        if np.isfinite(lag1[index])
                        else np.nan
                    ),
                    "N_Chains": len(self.seeds),
                    "N_Iterations": self.n_iter,
                    "Burn_In": self.burn_in,
                    "Retained_Draws_Total": int(
                        pooled_samples.shape[0]
                    ),
                    "Local_Steps": self.local_steps,
                    "Global_Probability": self.global_probability,
                    "Lambda_Judge": self.lambda_judge,
                    "Seed_List": ",".join(
                        str(seed) for seed in self.seeds
                    ),
                }
                self.results.append(row)

                if constraint_applied:
                    self.parameter_diagnostics.append(
                        {
                            "Season": season,
                            "Week": week,
                            "Contestant": contestant,
                            "Rule_Type": rule_type,
                            "Rhat": float(rhat[index]),
                            "ESS": float(ess[index]),
                            "Lag1_Autocorrelation": float(
                                lag1[index]
                            ),
                            "Posterior_Mean": float(
                                mean_values[index]
                            ),
                        }
                    )

            self.chain_diagnostics.extend(chain_rows)

            self.week_audit.append(
                {
                    "Season": season,
                    "Week": week,
                    "Contestant_Count": n_contestants,
                    "Eliminated_Count": len(eliminated_indices),
                    "Eliminated_Contestants": "; ".join(
                        group.loc[
                            group["Result"].eq("Eliminated"),
                            "Contestant",
                        ].astype(str)
                    ),
                    "Has_Inferred_Withdrawal": bool(
                        group["Is_Withdrawal"].any()
                    ),
                    "Withdrawal_Contestants": "; ".join(
                        group.loc[
                            group["Is_Withdrawal"],
                            "Contestant",
                        ].astype(str)
                    ),
                    "Rule_Type": rule_type,
                    "Constraint_Applied": constraint_applied,
                    "Constraint_Status": constraint_status,
                    "Sampling_Method": sampling_method,
                }
            )

    # ========================================================
    # 7. Save outputs
    # ========================================================
    def save(self) -> Dict[str, Path]:
        self.output_dir.mkdir(parents=True, exist_ok=True)

        model_output = pd.DataFrame(self.results)
        chain_output = pd.DataFrame(self.chain_diagnostics)
        parameter_output = pd.DataFrame(self.parameter_diagnostics)
        audit_output = pd.DataFrame(self.week_audit)

        model_path = self.output_dir / "MCMC_Model_Output_Final.csv"
        chain_path = self.output_dir / "MCMC_Chain_Diagnostics_Final.csv"
        parameter_path = (
            self.output_dir / "MCMC_Parameter_Diagnostics_Final.csv"
        )
        audit_path = self.output_dir / "MCMC_Week_Audit_Final.csv"
        workbook_path = self.output_dir / "MCMC_Final_Output.xlsx"
        config_path = self.output_dir / "MCMC_Run_Config.json"

        model_output.to_csv(
            model_path,
            index=False,
            encoding="utf-8-sig",
        )
        chain_output.to_csv(
            chain_path,
            index=False,
            encoding="utf-8-sig",
        )
        parameter_output.to_csv(
            parameter_path,
            index=False,
            encoding="utf-8-sig",
        )
        audit_output.to_csv(
            audit_path,
            index=False,
            encoding="utf-8-sig",
        )

        with pd.ExcelWriter(workbook_path) as writer:
            model_output.to_excel(
                writer,
                sheet_name="Posterior_Output",
                index=False,
            )
            chain_output.to_excel(
                writer,
                sheet_name="Chain_Diagnostics",
                index=False,
            )
            parameter_output.to_excel(
                writer,
                sheet_name="Parameter_Diagnostics",
                index=False,
            )
            audit_output.to_excel(
                writer,
                sheet_name="Week_Audit",
                index=False,
            )

        config = {
            "data_path": str(self.data_path),
            "n_iter": self.n_iter,
            "burn_in": self.burn_in,
            "seeds": self.seeds,
            "lambda_judge": self.lambda_judge,
            "local_steps": self.local_steps,
            "global_probability": self.global_probability,
            "constraint_policy": (
                "Apply likelihood only to weeks with exactly one recorded "
                "elimination and no inferred withdrawal. Other weeks use "
                "direct draws from the stated Dirichlet prior and are marked "
                "as prior-only."
            ),
        }
        config_path.write_text(
            json.dumps(config, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )

        constrained_weeks = int(
            audit_output["Constraint_Applied"].sum()
        )
        prior_only_weeks = int(
            (~audit_output["Constraint_Applied"]).sum()
        )

        print("\nFinal output saved.")
        print(f"Contestant-week rows: {len(model_output)}")
        print(f"Constrained weeks:     {constrained_weeks}")
        print(f"Prior-only weeks:      {prior_only_weeks}")
        print(f"Posterior output:      {model_path.resolve()}")
        print(f"Workbook:              {workbook_path.resolve()}")

        return {
            "model": model_path,
            "chain_diagnostics": chain_path,
            "parameter_diagnostics": parameter_path,
            "week_audit": audit_path,
            "workbook": workbook_path,
            "config": config_path,
        }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(
            "Generate final DWTS posterior outputs using the validated "
            "four-chain mixed Metropolis-Hastings sampler."
        )
    )
    parser.add_argument(
        "--data",
        required=True,
        help="Path to the input Excel or CSV file.",
    )
    parser.add_argument(
        "--output-dir",
        default="mcmc_final_output",
        help="Folder for all generated outputs.",
    )
    parser.add_argument("--n-iter", type=int, default=20_000)
    parser.add_argument("--burn-in", type=int, default=5_000)
    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        default=[2026, 2027, 2028, 2029],
    )
    parser.add_argument("--lambda-judge", type=float, default=2.0)
    parser.add_argument("--local-steps", type=int, default=5)
    parser.add_argument(
        "--global-probability",
        type=float,
        default=0.05,
    )
    parser.add_argument(
        "--mode",
        choices=["all", "representative"],
        default="all",
    )
    parser.add_argument("--season", type=int)
    parser.add_argument("--week", type=int)
    parser.add_argument(
        "--min-season",
        type=int,
        default=None,
        help="Optional targeted recomputation filter.",
    )
    parser.add_argument(
        "--only-constrained",
        action="store_true",
        help="Process only rule-constrained weeks.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    solver = DWTSSolver(
        data_path=args.data,
        output_dir=args.output_dir,
        n_iter=args.n_iter,
        burn_in=args.burn_in,
        seeds=args.seeds,
        lambda_judge=args.lambda_judge,
        local_steps=args.local_steps,
        global_probability=args.global_probability,
    )

    solver.run(
        mode=args.mode,
        representative_season=args.season,
        representative_week=args.week,
        min_season=args.min_season,
        only_constrained=args.only_constrained,
    )
    solver.save()


if __name__ == "__main__":
    main()
