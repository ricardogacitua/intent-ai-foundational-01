import itertools

from pathlib import Path

import numpy as np
import pandas as pd

from scipy.stats import (
	wilcoxon,
	friedmanchisquare,
	rankdata
)

from statsmodels.stats.multitest import (
	multipletests
)


class StatisticalAnalysis:

	def __init__(
		self,
		results_path="results/experiments.csv",
		seed=42
	):

		self.data = pd.read_csv(results_path)

		self.seed = seed

	def descriptive_statistics(self, metric):

		return self.data.groupby(
			["treatment", "budget"]
		)[metric].agg([
			"count",
			"mean",
			"median",
			"std",
			"min",
			"max"
		]).reset_index()

	def paired_data(
		self,
		metric,
		treatment_a,
		treatment_b,
		budget
	):

		subset = self.data[
			(self.data["budget"] == budget)
			& self.data["treatment"].isin([
				treatment_a,
				treatment_b
			])
		]

		aggregated = subset.groupby(
			["task_id", "treatment"]
		)[metric].mean().reset_index()

		paired = aggregated.pivot(
			index="task_id",
			columns="treatment",
			values=metric
		)

		if not {
			treatment_a,
			treatment_b
		}.issubset(paired.columns):

			return np.array([]), np.array([])

		paired = paired[
			[treatment_a, treatment_b]
		].dropna()

		return (
			paired[treatment_a].to_numpy(),
			paired[treatment_b].to_numpy()
		)

	def bootstrap_interval(
		self,
		differences,
		repetitions=10000,
		confidence=0.95
	):

		rng = np.random.default_rng(
			self.seed
		)

		samples = rng.choice(
			differences,
			size=(
				repetitions,
				len(differences)
			),
			replace=True
		)

		means = samples.mean(axis=1)

		alpha = 1 - confidence

		return (
			float(
				np.quantile(means, alpha / 2)
			),
			float(
				np.quantile(means, 1 - alpha / 2)
			)
		)

	@staticmethod
	def matched_rank_biserial(differences):

		differences = differences[
			differences != 0
		]

		if len(differences) == 0:

			return 0.0

		ranks = rankdata(
			np.abs(differences)
		)

		positive = ranks[
			differences > 0
		].sum()

		negative = ranks[
			differences < 0
		].sum()

		return float(
			(positive - negative)
			/ (positive + negative)
		)

	def compare(
		self,
		metric,
		treatment_a,
		treatment_b,
		budget
	):

		a, b = self.paired_data(
			metric,
			treatment_a,
			treatment_b,
			budget
		)

		if len(a) < 2:

			return {
				"metric": metric,
				"treatment_a": treatment_a,
				"treatment_b": treatment_b,
				"budget": budget,
				"paired_tasks": len(a),
				"status": "insufficient_data"
			}

		differences = a - b

		if np.all(differences == 0):

			statistic = 0.0

			p_value = 1.0

		else:

			statistic, p_value = wilcoxon(
				a,
				b,
				alternative="two-sided"
			)

		lower, upper = self.bootstrap_interval(
			differences
		)

		return {
			"metric": metric,
			"treatment_a": treatment_a,
			"treatment_b": treatment_b,
			"budget": budget,
			"paired_tasks": len(a),
			"mean_a": float(a.mean()),
			"mean_b": float(b.mean()),
			"mean_difference": float(
				differences.mean()
			),
			"ci_lower": lower,
			"ci_upper": upper,
			"wilcoxon_statistic": float(statistic),
			"p_value": float(p_value),
			"rank_biserial": (
				self.matched_rank_biserial(
					differences
				)
			),
			"status": "completed"
		}

	def omnibus_test(
		self,
		metric,
		budget,
		treatments
	):

		subset = self.data[
			self.data["budget"] == budget
		]

		table = subset.groupby(
			["task_id", "treatment"]
		)[metric].mean().unstack()

		table = table.reindex(
			columns=treatments
		).dropna()

		if len(table) < 2 or len(treatments) < 3:

			return {
				"status": "insufficient_data"
			}

		if (table.nunique(axis=1) == 1).all():

			return {
				"statistic": 0.0,
				"p_value": 1.0,
				"paired_tasks": len(table)
			}

		statistic, p_value = friedmanchisquare(
			*[
				table[treatment].to_numpy()
				for treatment in treatments
			]
		)

		return {
			"statistic": float(statistic),
			"p_value": float(p_value),
			"paired_tasks": len(table)
		}

	def pairwise_analysis(
		self,
		metric,
		budget,
		comparisons=None
	):

		if comparisons is None:

			treatments = sorted(
				self.data["treatment"].unique()
			)

			comparisons = list(
				itertools.combinations(
					treatments,
					2
				)
			)

		results = [
			self.compare(
				metric,
				treatment_a,
				treatment_b,
				budget
			)
			for treatment_a, treatment_b
			in comparisons
		]

		frame = pd.DataFrame(results)

		if "p_value" in frame.columns:

			valid = frame["p_value"].notna()

			if valid.any():

				reject, adjusted, _, _ = multipletests(
					frame.loc[valid, "p_value"],
					alpha=0.05,
					method="holm"
				)

				frame.loc[
					valid,
					"adjusted_p_value"
				] = adjusted

				frame.loc[
					valid,
					"significant"
				] = reject

		return frame

	def export(
		self,
		output="results/statistics"
	):

		output = Path(output)

		output.mkdir(
			parents=True,
			exist_ok=True
		)

		metrics = [
			"intention_fidelity",
			"hard_constraint_compliance",
			"unauthorized_decision_rate",
			"questions_asked",
			"interaction_cost"
		]

		comparisons = [
			("T1", "T0"),
			("T3", "T1"),
			("T4", "T3"),
			("T5", "T4"),
			("T5", "T2"),
			("T5", "T0")
		]

		for metric in metrics:

			if metric not in self.data.columns:

				continue

			descriptive = self.descriptive_statistics(
				metric
			)

			descriptive.to_csv(
				output / f"{metric}_descriptive.csv",
				index=False
			)

			for budget in sorted(
				self.data["budget"].unique()
			):

				results = self.pairwise_analysis(
					metric,
					budget,
					comparisons
				)

				results.to_csv(
					output / f"{metric}_budget_{budget}.csv",
					index=False
				)


if __name__ == "__main__":

	analysis = StatisticalAnalysis()

	analysis.export()