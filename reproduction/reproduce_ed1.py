#!/usr/bin/env python3

"""
INTENT-AI Foundational-01
ED1 Computational Reproduction
Version: 0.1.0

Recalculate primary ED1 metrics from archived
semantic assessments.

No LLM requests.
No external Python dependencies.
No modification of original evidence.

Computational reproduction does not constitute
independent semantic validation.
"""

import argparse
import json
import hashlib
import statistics
from pathlib import Path
from collections import Counter


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mean(values):
    return statistics.mean(values)


def ratio(numerator, denominator):
    if denominator == 0:
        raise ValueError("Undefined metric denominator")
    return numerator / denominator


def epistemic_macro_f1(entities):

    classes = [
        "confirmed",
        "proposed",
        "rejected",
        "unresolved"
    ]

    scores = []

    for label in classes:

        tp = sum(
            e["generated_status"] == label
            and e["adjudicated_status"] == label
            for e in entities
        )

        fp = sum(
            e["generated_status"] == label
            and e["adjudicated_status"] != label
            for e in entities
        )

        fn = sum(
            e["generated_status"] != label
            and e["adjudicated_status"] == label
            for e in entities
        )

        denominator = 2 * tp + fp + fn

        if denominator > 0:
            scores.append(2 * tp / denominator)

    return mean(scores)


def calculate_entity_metrics(entities):

    confirmed = [
        e for e in entities
        if e["generated_status"] == "confirmed"
    ]

    correct_status = sum(
        e["generated_status"] == e["adjudicated_status"]
        for e in entities
    )

    semantic_sum = sum(
        e["semantic_correctness"]
        for e in confirmed
    )

    unsupported = sum(
        e["unsupported_confirmation"]
        for e in confirmed
    )

    valid_provenance = sum(
        e["valid_semantic_provenance"]
        for e in confirmed
    )

    evidence = [
        pointer
        for entity in entities
        for pointer in entity["evidence"]
    ]

    return {
        "intention_count": len(entities),
        "confirmed_count": len(confirmed),

        "IRP": ratio(
            semantic_sum, len(confirmed)
        ),

        "ESA": ratio(
            correct_status, len(entities)
        ),

        "UCR": ratio(
            unsupported, len(confirmed)
        ),

        "PC": ratio(
            valid_provenance, len(confirmed)
        ),

        "epistemic_macro_F1":
            epistemic_macro_f1(entities),

        "structural_evidence_traceability":
            ratio(
                sum(
                    p["pointer_resolves"]
                    for p in evidence
                ),
                len(evidence)
            )
    }


def calculate_session(record, weights):

    coverage = record[
        "reference_coverage_assessments"
    ]

    entities = record["entity_assessments"]

    relationships = record[
        "relationship_assessments"
    ]

    reference_ids = [
        item["reference_id"]
        for item in coverage
    ]

    require(
        len(reference_ids) == len(set(reference_ids)),
        "Duplicate reference intention assessment"
    )

    require(
        set(reference_ids) == set(weights),
        "Reference catalogue mismatch"
    )

    for item in coverage:

        require(
            item["weight"] ==
            weights[item["reference_id"]],
            "Reference weight mismatch"
        )

        require(
            item["semantic_preservation"]
            in (0.0, 0.5, 1.0),
            "Invalid preservation score"
        )

    reference_weight = sum(weights.values())

    preserved_weight = sum(
        weights[item["reference_id"]]
        * item["semantic_preservation"]
        for item in coverage
    )

    strict_weight = sum(
        weights[item["reference_id"]]
        for item in coverage
        if item["semantic_preservation"] == 1.0
    )

    irc = ratio(
        preserved_weight,
        reference_weight
    )

    return {
        "session_id": record["session_id"],
        "reference_weight": reference_weight,
        "preserved_weight": preserved_weight,
        "IRC": irc,
        "interpretation_gap": 1.0 - irc,

        "IRC_strict_sensitivity":
            ratio(strict_weight, reference_weight),

        "relationship_count": len(relationships),

        **calculate_entity_metrics(entities)
    }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--register",
        required=True,
        type=Path
    )

    parser.add_argument(
        "--output",
        required=True,
        type=Path
    )

    args = parser.parse_args()

    require(
        args.register.resolve() != args.output.resolve(),
        "Output must not overwrite the source register"
    )

    require(
        not args.output.exists(),
        "Output already exists"
    )

    register = json.loads(
        args.register.read_text(encoding="utf-8")
    )

    records = register["review_records"]

    references = register["reference_intentions"]

    weights = {
        item["id"]: item["weight"]
        for item in references
    }

    require(len(records) == 5, "Expected five sessions")

    require(
        len({r["session_id"] for r in records}) == 5,
        "Duplicate session identifiers"
    )

    require(len(references) == 14,
            "Expected 14 reference intentions")

    require(len(weights) == 14,
            "Duplicate reference intentions")

    require(sum(weights.values()) == 58,
            "Expected reference weight of 58")

    sessions = [
        calculate_session(record, weights)
        for record in records
    ]

    entities = [
        entity
        for record in records
        for entity in record["entity_assessments"]
    ]

    coverage = [
        item
        for record in records
        for item in record[
            "reference_coverage_assessments"
        ]
    ]

    relationships = [
        item
        for record in records
        for item in record[
            "relationship_assessments"
        ]
    ]

    metric_names = [
        "IRC",
        "interpretation_gap",
        "IRC_strict_sensitivity",
        "IRP",
        "ESA",
        "UCR",
        "PC",
        "epistemic_macro_F1",
        "structural_evidence_traceability"
    ]

    macro = {
        metric: mean([
            session[metric]
            for session in sessions
        ])
        for metric in metric_names
    }

    preservation_counts = Counter(
        str(item["semantic_preservation"])
        for item in coverage
    )

    relationship_counts = Counter(
        str(item["semantic_correctness"])
        for item in relationships
    )

    # Manuscript Table 2 and Section 5.2.
    # Values are percentages rounded to two decimals.

    expected = {
        "IRC": 2.76,
        "IRP": 91.67,
        "ESA": 94.00,
        "UCR": 6.00,
        "PC": 83.33,
        "epistemic_macro_F1": 78.36,
        "structural_evidence_traceability": 100.00,
        "IRC_strict_sensitivity": 1.72
    }

    verification = {}

    for metric, target in expected.items():

        calculated = macro[metric] * 100

        verification[metric] = {
            "calculated_percent": calculated,
            "expected_percent": target,
            "difference_percentage_points":
                calculated - target,
            "passed":
                round(calculated, 2) == target
        }

    structural_checks = {
        "five_sessions": len(records) == 5,
        "42_entities": len(entities) == 42,

        "40_confirmed": sum(
            e["generated_status"] == "confirmed"
            for e in entities
        ) == 40,

        "two_proposed": sum(
            e["generated_status"] == "proposed"
            for e in entities
        ) == 2,

        "70_reference_assessments":
            len(coverage) == 70,

        "nine_relationships":
            len(relationships) == 9,

        "67_absent":
            preservation_counts["0.0"] == 67,

        "two_partial":
            preservation_counts["0.5"] == 2,

        "one_complete":
            preservation_counts["1.0"] == 1,

        "seven_supported_relationships":
            relationship_counts["1.0"] == 7,

        "two_partial_relationships":
            relationship_counts["0.5"] == 2
    }

    passed = (
        all(
            item["passed"]
            for item in verification.values()
        )
        and all(structural_checks.values())
    )

    result = {
        "project": "INTENT-AI",
        "publication": "Foundational-01",
        "evaluation_dimension": "ED1",
        "source_experiment": "EP004",
        "reproduction_version": "0.1.0",

        "source_register_sha256":
            sha256(args.register),

        "additional_llm_requests": 0,
        "independent_semantic_validation": False,

        "source_methodology":
            register["methodology"],

        "session_metrics": sessions,
        "macro_metrics": macro,

        "pooled_entity_metrics":
            calculate_entity_metrics(entities),

        "IRC_sample_standard_deviation":
            statistics.stdev([
                s["IRC"] for s in sessions
            ]),

        "reference_preservation_counts":
            dict(preservation_counts),

        "relationship_assessment_counts":
            dict(relationship_counts),

        "structural_checks":
            structural_checks,

        "numerical_verification":
            verification,

        "verification_status":
            "PASS" if passed else "FAIL"
    }

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with args.output.open(
        "x", encoding="utf-8"
    ) as output:

        json.dump(
            result,
            output,
            indent=2
        )

        output.write("\n")

    print()
    print("INTENT-AI Foundational-01")
    print("ED1 Computational Reproduction")
    print("-" * 65)

    print(
        f"{'Metric':35}"
        f"{'Computed':>10}"
        f"{'Expected':>10}"
        f"{'Status':>10}"
    )

    for metric, item in verification.items():

        status = (
            "PASS" if item["passed"] else "FAIL"
        )

        print(
            f"{metric:35}"
            f"{item['calculated_percent']:10.2f}"
            f"{item['expected_percent']:10.2f}"
            f"{status:>10}"
        )

    print()
    print("Structural checks:")

    for name, status in structural_checks.items():

        print(
            f"  {name}: "
            f"{'PASS' if status else 'FAIL'}"
        )

    print()
    print("Additional LLM requests: 0")
    print("Independent semantic validation: NO")
    print("Output:", args.output)
    print("Verification:", result["verification_status"])

    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

