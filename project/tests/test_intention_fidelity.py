
import pytest

from benchmark.schema import ReferenceIntention

from evaluation.intention_fidelity import (
	IntentionFidelityEvaluator
)


def make_intentions():

	return [

		ReferenceIntention(
			id="I1",
			description="First intention",
			intention_type="functional",
			weight=3,
			acceptance_ids=["AT1"],
			initially_communicated=1
		),

		ReferenceIntention(
			id="I2",
			description="Second intention",
			intention_type="constraint",
			weight=1,
			acceptance_ids=["AT2"],
			initially_communicated=0
		)
	]


def test_perfect_fidelity():

	evaluator = IntentionFidelityEvaluator()

	result = evaluator.evaluate(
		make_intentions(),
		{"I1": 1, "I2": 1}
	)

	assert result["intention_fidelity"] == 1

	assert result["behavioral_gap"] == 0


def test_weighted_fidelity():

	evaluator = IntentionFidelityEvaluator()

	result = evaluator.evaluate(
		make_intentions(),
		{"I1": 1, "I2": 0}
	)

	assert result["intention_fidelity"] == (
		pytest.approx(0.75)
	)

	assert result["behavioral_gap"] == (
		pytest.approx(0.25)
	)


def test_zero_fidelity():

	evaluator = IntentionFidelityEvaluator()

	result = evaluator.evaluate(
		make_intentions(),
		{}
	)

	assert result["intention_fidelity"] == 0
