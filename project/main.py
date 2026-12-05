
from benchmark.builder import build_b001
from benchmark.loader import BenchmarkLoader
from benchmark.validator import BenchmarkValidator

from framework.uncertainty_estimator import (
	UncertaintyEstimator
)

from framework.consequence_estimator import (
	ConsequenceEstimator
)

from evaluation.intention_fidelity import (
	IntentionFidelityEvaluator
)


def characterize(task):

	reference = task.reference

	total_weight = sum(
		i.weight for i in reference.intentions
	)

	completeness = sum(

		i.weight * i.initially_communicated

		for i in reference.intentions

	) / total_weight

	return {

		"task_id": task.public.id,

		"title": task.public.title,

		"intentions": len(reference.intentions),

		"decisions": len(reference.decisions),

		"gaps": len(reference.gaps),

		"acceptance_tests": len(
			reference.acceptance_tests
		),

		"requirements_completeness": completeness
	}


def main():

	build_b001()

	loader = BenchmarkLoader()

	task = loader.load_task("B001")

	validator = BenchmarkValidator()

	validator.assert_valid(task)

	print("\nBENCHMARK CHARACTERIZATION")

	for key, value in characterize(task).items():

		print(f"{key}: {value}")

	uncertainty = UncertaintyEstimator()

	probabilities = uncertainty.estimate_probabilities(

		alternatives=["private", "public"],

		samples=[
			"private",
			"private",
			"public",
			"private",
			"public"
		]
	)

	entropy = uncertainty.normalized_entropy(
		probabilities
	)

	print("\nILLUSTRATIVE UNCERTAINTY")

	print(probabilities)

	print(f"Normalized entropy: {entropy:.4f}")

	consequence = ConsequenceEstimator()

	loss_matrix = {

		"private": {
			"private": 0,
			"public": 20
		},

		"public": {
			"private": 20,
			"public": 0
		}
	}

	best, loss = consequence.minimum_expected_loss(

		probabilities,

		loss_matrix,

		["private", "public"]
	)

	print("\nILLUSTRATIVE EXPECTED LOSS")

	print("Minimum-loss alternative:", best)

	print("Expected loss:", loss)

	evaluator = IntentionFidelityEvaluator()

	# Synthetic demonstration only.
	# Not derived from generated software.

	satisfaction = {

		intention.id: float(
			intention.id in {
				"I001",
				"I002",
				"I005",
				"I006",
				"I008"
			}
		)

		for intention in task.reference.intentions
	}

	result = evaluator.evaluate(

		task.reference.intentions,

		satisfaction
	)

	print("\nILLUSTRATIVE INTENTION FIDELITY")

	print(result)


if __name__ == "__main__":

	main()
