
import pytest

from framework.uncertainty_estimator import (
	UncertaintyEstimator
)


def test_maximum_uncertainty():

	estimator = UncertaintyEstimator()

	result = estimator.normalized_entropy({
		"a": 0.5,
		"b": 0.5
	})

	assert result == pytest.approx(1.0)


def test_zero_uncertainty():

	estimator = UncertaintyEstimator()

	result = estimator.normalized_entropy({
		"a": 1.0,
		"b": 0.0
	})

	assert result == pytest.approx(0.0)


def test_probability_normalization():

	estimator = UncertaintyEstimator()

	probabilities = estimator.estimate_probabilities(

		["a", "b"],

		["a", "a", "b"]
	)

	assert sum(
		probabilities.values()
	) == pytest.approx(1.0)


def test_invalid_distribution():

	estimator = UncertaintyEstimator()

	with pytest.raises(ValueError):

		estimator.normalized_entropy({
			"a": 0.8,
			"b": 0.8
		})
