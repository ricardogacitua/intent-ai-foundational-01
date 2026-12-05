
import math


class ConsequenceEstimator:

	def expected_loss(
		self,
		alternative,
		probabilities,
		loss_matrix
	):

		if not probabilities:
			raise ValueError("Empty probabilities.")

		if any(
			not math.isfinite(p) or p < 0
			for p in probabilities.values()
		):
			raise ValueError("Invalid probabilities.")

		if not math.isclose(
			sum(probabilities.values()),
			1.0,
			abs_tol=1e-8
		):
			raise ValueError(
				"Probabilities must sum to one."
			)

		return sum(
			probability
			* loss_matrix[alternative][preferred]

			for preferred, probability
			in probabilities.items()
		)

	def minimum_expected_loss(
		self,
		probabilities,
		loss_matrix,
		feasible_alternatives
	):

		feasible = list(feasible_alternatives)

		if not feasible:
			raise ValueError(
				"No feasible alternatives."
			)

		losses = {

			alternative: self.expected_loss(
				alternative,
				probabilities,
				loss_matrix
			)

			for alternative in feasible
		}

		best = min(losses, key=losses.get)

		return best, losses[best]

	def expected_perfect_information_value(
		self,
		probabilities,
		loss_matrix,
		feasible_alternatives
	):

		feasible = list(feasible_alternatives)

		_, current_loss = (
			self.minimum_expected_loss(
				probabilities,
				loss_matrix,
				feasible
			)
		)

		informed_loss = sum(

			probability * min(
				loss_matrix[a][preferred]
				for a in feasible
			)

			for preferred, probability
			in probabilities.items()
		)

		return max(
			0.0,
			current_loss - informed_loss
		)
