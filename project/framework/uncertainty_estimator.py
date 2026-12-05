
import math

from collections import Counter


class UncertaintyEstimator:

	def __init__(self, alpha=0.5):

		if alpha < 0:
			raise ValueError("Invalid smoothing.")

		self.alpha = alpha

	def estimate_probabilities(
		self,
		alternatives,
		samples
	):

		alternatives = list(alternatives)

		if not alternatives:
			raise ValueError("Empty alternative set.")

		if len(alternatives) != len(set(alternatives)):
			raise ValueError("Duplicate alternatives.")

		if any(s not in alternatives for s in samples):
			raise ValueError("Unknown sampled alternative.")

		counts = Counter(samples)

		denominator = (
			len(samples)
			+ self.alpha * len(alternatives)
		)

		if denominator == 0:

			return {
				a: 1 / len(alternatives)
				for a in alternatives
			}

		return {
			a: (
				counts[a] + self.alpha
			) / denominator

			for a in alternatives
		}

	def normalized_entropy(self, probabilities):

		values = list(probabilities.values())

		if not values:
			raise ValueError("Empty distribution.")

		if any(
			not math.isfinite(p) or p < 0
			for p in values
		):
			raise ValueError("Invalid probabilities.")

		if not math.isclose(
			sum(values), 1.0, abs_tol=1e-8
		):
			raise ValueError(
				"Probabilities must sum to one."
			)

		if len(values) == 1:
			return 0.0

		entropy = -sum(
			p * math.log(p)
			for p in values
			if p > 0
		)

		return entropy / math.log(len(values))

	def update_decision(self, decision, samples):

		probabilities = self.estimate_probabilities(
			[a.id for a in decision.alternatives],
			samples
		)

		for alternative in decision.alternatives:

			alternative.probability = probabilities[
				alternative.id
			]

		decision.uncertainty = (
			self.normalized_entropy(probabilities)
		)

		return decision
