
import math

from collections import defaultdict


class IntentionFidelityEvaluator:

	def evaluate(
		self,
		reference_intentions,
		satisfaction
	):

		if not reference_intentions:

			raise ValueError(
				"Empty reference intention set."
			)

		weighted_sum = 0.0

		total_weight = 0.0

		unweighted_sum = 0.0

		category_scores = defaultdict(list)

		for intention in reference_intentions:

			score = float(
				satisfaction.get(intention.id, 0.0)
			)

			if not math.isfinite(score):
				raise ValueError("Invalid satisfaction.")

			if not 0 <= score <= 1:
				raise ValueError(
					"Satisfaction must be in [0,1]."
				)

			weight = intention.weight

			weighted_sum += weight * score

			total_weight += weight

			unweighted_sum += score

			category_scores[
				intention.intention_type.value
			].append((weight, score))

		fidelity = weighted_sum / total_weight

		return {

			"intention_fidelity": fidelity,

			"unweighted_fidelity": (
				unweighted_sum
				/ len(reference_intentions)
			),

			"behavioral_gap": 1 - fidelity,

			"category_fidelity": {

				category: (
					sum(w * s for w, s in values)
					/ sum(w for w, _ in values)
				)

				for category, values
				in category_scores.items()
			}
		}

	def from_acceptance_results(
		self,
		reference_intentions,
		acceptance_results
	):

		satisfaction = {}

		for intention in reference_intentions:

			scores = [
				float(
					acceptance_results.get(test_id, False)
				)

				for test_id in intention.acceptance_ids
			]

			if not scores:

				satisfaction[intention.id] = 0.0

			elif intention.mandatory:

				satisfaction[intention.id] = min(scores)

			else:

				satisfaction[intention.id] = (
					sum(scores) / len(scores)
				)

		return self.evaluate(
			reference_intentions,
			satisfaction
		)
