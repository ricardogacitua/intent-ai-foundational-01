"""
INTENT-AI Foundational-01
ED3 Computational Reproduction
Version: 0.1.1

Independent decision-level probability and
uncertainty recalculation from archived observations.

No external dependencies.
No LLM requests.
No modification of original evidence.
"""

import argparse
import hashlib
import json
import math
import statistics

from collections import Counter
from pathlib import Path


LAMBDA = 0.5
UNKNOWN = "other_or_unknown"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def entropy(probabilities):

    values = list(probabilities)

    if len(values) <= 1:
        return 0.0

    return -sum(
        p * math.log(p)
        for p in values
        if p > 0
    ) / math.log(len(values))


def calculate_decision(observations, specification):

    decision_id = specification["decision_id"]

    alternatives = specification["alternatives"]

    acceptable = specification["acceptable_alternatives"]

    reference = specification["reference_alternative"]

    require(
        len(alternatives) == len(set(alternatives)),
        f"Duplicate alternative: {decision_id}"
    )

    require(
        UNKNOWN in alternatives or reference is None,
        f"Missing unknown category: {decision_id}"
    )

    require(
        set(acceptable) <= set(alternatives),
        f"Invalid acceptable alternatives: {decision_id}"
    )

    selections = [
        observation["interpretations"][decision_id]
        for observation in observations
    ]

    require(
        set(selections) <= set(alternatives),
        f"Unexpected interpretation: {decision_id}"
    )

    counts = Counter(selections)

    n = len(selections)

    k = len(alternatives)

    probabilities = {
        alternative:
            (counts[alternative] + LAMBDA)
            / (n + k * LAMBDA)
        for alternative in alternatives
    }

    frequencies = {
        alternative: counts[alternative] / n
        for alternative in alternatives
    }

    confidence = max(probabilities.values())

    tied = [
        alternative
        for alternative in alternatives
        if math.isclose(
            probabilities[alternative],
            confidence,
            rel_tol=1e-12,
            abs_tol=1e-12
        )
    ]

    substantive = [
        p for alternative, p in probabilities.items()
        if alternative != UNKNOWN
    ]

    substantive_mass = sum(substantive)

    conditional_entropy = entropy([
        p / substantive_mass
        for p in substantive
    ])

    result = {
        "decision_id": decision_id,
        "description": specification["description"],
        "authority": specification["authority"],
        "sample_count": n,
        "smoothing_lambda": LAMBDA,
        "alternatives": alternatives,
        "acceptable_alternatives": acceptable,
        "reference_alternative": reference,

        "counts": {
            alternative: counts[alternative]
            for alternative in alternatives
        },

        "empirical_frequencies": frequencies,
        "probabilities": probabilities,

        "entropy": entropy(probabilities.values()),

        "conditional_substantive_entropy":
            conditional_entropy,

        "confidence": confidence,

        "tied_alternatives": tied,
        "prediction_tie": len(tied) > 1,

        "unknown_count": counts[UNKNOWN],
        "unknown_frequency": frequencies.get(UNKNOWN, 0.0),
        "unknown_probability": probabilities.get(UNKNOWN),

        "acceptable_selection_frequency": sum(
            frequencies[a] for a in acceptable
        )
    }

    if reference is not None:

        require(
            reference in alternatives,
            f"Invalid reference: {decision_id}"
        )

        result["reference_probability"] = (
            probabilities[reference]
        )

        result["brier_score"] = sum(
            (
                probabilities[a]
                - float(a == reference)
            ) ** 2
            for a in alternatives
        )

        result["uniform_brier_score"] = sum(
            (1 / k - float(a == reference)) ** 2
            for a in alternatives
        )

    return result


def equal(actual, expected):

    if actual is None or expected is None:
        return actual is expected

    if isinstance(expected, bool):
        return actual is expected

    if isinstance(expected, (int, float)):
        return (
            isinstance(actual, (int, float))
            and math.isclose(
                actual,
                expected,
                rel_tol=1e-10,
                abs_tol=1e-12
            )
        )

    if isinstance(expected, dict):

        return (
            isinstance(actual, dict)
            and set(actual) == set(expected)
            and all(
                equal(actual[k], expected[k])
                for k in expected
            )
        )

    if isinstance(expected, list):

        return (
            isinstance(actual, list)
            and len(actual) == len(expected)
            and all(
                equal(a, b)
                for a, b in zip(actual, expected)
            )
        )

    return actual == expected


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--package", required=True, type=Path
    )

    parser.add_argument(
        "--output", required=True, type=Path
    )

    args = parser.parse_args()

    package = args.package.resolve()

    output = args.output.resolve()

    require(
        not output.is_relative_to(package),
        "Output must be outside original package"
    )

    require(
        not output.exists(),
        "Output already exists"
    )

    directory = (
        package /
        "experiments/EP005/analysis/"
        "EP005_ED3_empirical_evaluation_v1.0.0"
    )

    observations_path = (
        directory / "EP005_ED3_observations.json"
    )

    metrics_path = (
        directory / "EP005_ED3_decision_metrics.json"
    )

    observations = load(observations_path)

    archived = load(metrics_path)

    require(
        len(observations) == 30,
        "Expected 30 observations"
    )

    require(
        len(archived) == 10,
        "Expected ten decision specifications"
    )

    expected_decisions = {
        f"D{i:03d}" for i in range(1, 11)
    }

    require(
        {d["decision_id"] for d in archived}
        == expected_decisions,
        "Decision catalogue mismatch"
    )

    require(
        len({
            o["sample_id"] for o in observations
        }) == 30,
        "Duplicate sample identifier"
    )

    require(
        {o["sample_index"] for o in observations}
        == set(range(1, 31)),
        "Sample index mismatch"
    )

    for observation in observations:

        require(
            set(observation["interpretations"])
            == expected_decisions,
            "Incomplete interpretation observation"
        )

    require(
        sum(
            len(o["interpretations"])
            for o in observations
        ) == 300,
        "Expected 300 interpretation selections"
    )

    decisions = [
        calculate_decision(observations, target)
        for target in archived
    ]

    verification = []

    def check(label, actual, expected):

        verification.append({
            "check": label,
            "computed": actual,
            "expected": expected,
            "passed": equal(actual, expected)
        })

    for actual, expected in zip(decisions, archived):

        decision_id = actual["decision_id"]

        for metric in (
            "sample_count",
            "smoothing_lambda",
            "counts",
            "empirical_frequencies",
            "probabilities",
            "entropy",
            "conditional_substantive_entropy",
            "confidence",
            "tied_alternatives",
            "prediction_tie",
            "unknown_count",
            "unknown_frequency",
            "unknown_probability",
            "acceptable_selection_frequency",
            "reference_probability",
            "brier_score",
            "uniform_brier_score"
        ):

            if metric in actual:

                require(
                    metric in expected,
                    f"Missing archived metric: "
                    f"{decision_id}/{metric}"
                )

                check(
                    f"{decision_id}/{metric}",
                    actual[metric],
                    expected[metric]
                )

        check(
            f"{decision_id}/probability_mass",
            sum(actual["probabilities"].values()),
            1.0
        )

        check(
            f"{decision_id}/count_total",
            sum(actual["counts"].values()),
            30
        )

    unique = [
        d for d in decisions
        if d["reference_alternative"] is not None
    ]

    check(
        "unique_reference_decisions",
        len(unique),
        8
    )

    aggregate = {
        "decision_count": len(decisions),
        "unique_reference_decision_count": len(unique),

        "mean_entropy_all_decisions":
            statistics.mean(
                d["entropy"] for d in decisions
            ),

        "mean_confidence_all_decisions":
            statistics.mean(
                d["confidence"] for d in decisions
            ),

        "mean_brier_unique_reference":
            statistics.mean(
                d["brier_score"] for d in unique
            ),

        "mean_reference_probability":
            statistics.mean(
                d["reference_probability"]
                for d in unique
            )
    }

    failed = [
        item for item in verification
        if not item["passed"]
    ]

    result = {
        "project": "INTENT-AI",
        "publication": "Foundational-01",
        "evaluation_dimension": "ED3",
        "source_campaign": "EP005_C002",
        "reproduction_version": "0.1.1",

        "scope":
            "DECISION_LEVEL_PROBABILISTIC_METRICS",

        "source_checksums": {
            "observations": sha256(observations_path),
            "archived_metrics": sha256(metrics_path)
        },

        "sample_count": len(observations),
        "interpretation_count": 300,

        "decisions": decisions,
        "aggregate": aggregate,

        "verification": verification,

        "additional_llm_requests": 0,

        "verification_status":
            "PASS" if not failed else "FAIL"
    }

    output.parent.mkdir(
        parents=True, exist_ok=True
    )

    with output.open("x", encoding="utf-8") as handle:

        json.dump(result, handle, indent=2)

        handle.write("\n")

    print()
    print("INTENT-AI Foundational-01")
    print("ED3 Computational Reproduction")
    print("-" * 76)

    print(
        f"{'Decision':10}"
        f"{'Dominant interpretation':26}"
        f"{'Entropy':>10}"
        f"{'Confidence':>12}"
        f"{'Ref. prob.':>12}"
    )

    for decision in decisions:

        dominant = "/".join(
            decision["tied_alternatives"]
        )

        reference_probability = decision.get(
            "reference_probability"
        )

        ref = (
            f"{reference_probability:.4f}"
            if reference_probability is not None
            else "N/A"
        )

        print(
            f"{decision['decision_id']:10}"
            f"{dominant:26}"
            f"{decision['entropy']:10.4f}"
            f"{decision['confidence']:12.4f}"
            f"{ref:>12}"
        )

    print()
    print("Samples:", len(observations))
    print("Decisions:", len(decisions))
    print("Interpretation observations: 300")
    print("Unique reference decisions:", len(unique))

    print()
    print("Verification checks:", len(verification))
    print("Passed:", len(verification) - len(failed))
    print("Failed:", len(failed))

    for item in failed:

        print(
            "FAIL:", item["check"],
            "computed =", item["computed"],
            "expected =", item["expected"]
        )

    print()
    print("Additional LLM requests: 0")
    print("Output:", output)
    print("Verification:", result["verification_status"])

    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
