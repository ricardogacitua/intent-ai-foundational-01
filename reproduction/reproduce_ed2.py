#!/usr/bin/env python3

"""
INTENT-AI Foundational-01
ED2 Computational Reproduction
Version: 0.1.1

Recalculate gap detection metrics from archived
qualitative adjudication records.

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


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def divide(numerator, denominator):
    return numerator / denominator if denominator else None


def f1(precision, recall):
    if precision is None or recall is None:
        return None

    if precision + recall == 0:
        return 0.0

    return 2 * precision * recall / (precision + recall)


def summarise(values):

    values = [v for v in values if v is not None]

    if not values:
        return {
            "n": 0,
            "mean": None,
            "median": None,
            "sd": None,
            "min": None,
            "max": None
        }

    return {
        "n": len(values),
        "mean": statistics.mean(values),
        "median": statistics.median(values),
        "sd": (
            statistics.stdev(values)
            if len(values) > 1 else None
        ),
        "min": min(values),
        "max": max(values)
    }


def reference_configuration(evidence):

    # Locate the archived semantic reference artefact
    # without relying on the original VM directory.

    def walk(obj):

        if isinstance(obj, dict):

            if "reference_configurations" in obj:

                configs = obj["reference_configurations"]

                if (
                    isinstance(configs, dict)
                    and {"A", "A-S", "B"} <= set(configs)
                ):
                    yield configs

            for value in obj.values():
                yield from walk(value)

        elif isinstance(obj, list):

            for value in obj:
                yield from walk(value)

    candidates = list(walk(evidence))

    require(
        bool(candidates),
        "Historical reference configurations not found"
    )

    configs = candidates[0]

    expected_ids = {
        "A": {f"G{i:03d}" for i in range(1, 9)},
        "A-S": {
            f"G{i:03d}" for i in range(1, 9)
            if i != 5
        },
        "B": {f"G{i:03d}" for i in range(1, 14)}
    }

    for name, ids in expected_ids.items():

        require(
            set(configs[name]["gap_ids"]) == ids,
            f"Unexpected reference membership: {name}"
        )

    return configs


def reference_weights(catalogues):

    data = catalogues["catalogues"][
        "reference/reference_consequences.json"
    ]["content"]["consequences"]

    decision_weights = {}

    for item in data:

        decision = item["decision_id"]

        weight = item["total_loss"]

        decision_weights[decision] = max(
            decision_weights.get(decision, 0),
            weight
        )

    # Original G001-G008 correspond to D001-D008.

    weights = {
        f"G{i:03d}": decision_weights[f"D{i:03d}"]
        for i in range(1, 9)
    }

    require(
        sum(weights.values()) == 74,
        "Primary reference weight mismatch"
    )

    require(
        sum(v for k, v in weights.items()
            if k != "G005") == 66,
        "Sensitivity reference weight mismatch"
    )

    return weights


def calculate_configuration(
    decisions, config, weights
):

    reference = set(config["gap_ids"])

    matched = {
        item["target"]
        for item in decisions
        if item["status"] == "FULL_MATCH"
        and item["target"] in reference
    }

    # Novelty is relative to the active reference
    # configuration. A full match outside that
    # configuration is a valid novel detection.

    novel = {
        item["target"]
        for item in decisions
        if item["target"] is not None
        and (
            item["status"] == "VALID_OUT_OF_REFERENCE"
            or (
                item["status"] == "FULL_MATCH"
                and item["target"] not in reference
            )
        )
    }

    n_pred = len(decisions)
    n_ref = len(reference)

    tp = len(matched)
    fp = n_pred - tp
    fn = n_ref - tp

    precision = divide(tp, n_pred)
    recall = divide(tp, n_ref)

    if all(g in weights for g in reference):

        cwgr = divide(
            sum(weights[g] for g in matched),
            sum(weights[g] for g in reference)
        )

    else:
        cwgr = None

    return {
        "N_pred": n_pred,
        "N_ref": n_ref,
        "TP": tp,
        "FP_closed": fp,
        "FN": fn,
        "VN": len(novel),
        "GDP": precision,
        "GDR": recall,
        "GDF1": f1(precision, recall),
        "CWGR": cwgr,
        "matched_reference_gaps": sorted(matched)
    }


def compare(actual, expected):

    if actual is None or expected is None:
        return actual is expected

    if isinstance(expected, (int, float)):

        return math.isclose(
            actual,
            expected,
            rel_tol=1e-10,
            abs_tol=1e-12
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

    ed2 = package / "experiments/EP003/analysis"

    ed1 = package / "experiments/EP004/analysis"

    paths = {

        "register":
            ed2 /
            "EP003_consolidated_results_v1.0.0/"
            "EP003_qualitative_adjudication_register.json",

        "archived_results":
            ed2 /
            "EP003_consolidated_results_v1.0.0/"
            "EP003_consolidated_analysis.json",

        "mapping":
            ed2 /
            "EP003_empirical_review_v1.0.0/"
            "EP003_custodian_mapping.json",

        "invalid":
            ed2 /
            "EP003_empirical_review_v1.0.0/"
            "EP003_invalid_output_diagnostics.json",

        "catalogues":
            ed2 / "EP003_reference_catalogues.json",

        "reference_evidence":
            ed1 /
            "EP004_ED1_evidence_v1.0.0/"
            "EP004_ED1_evidence.json"
    }

    data = {
        key: load(path)
        for key, path in paths.items()
    }

    register = data["register"]
    archived = data["archived_results"]
    invalid = data["invalid"]

    mapping = {
        item["review_id"]: item
        for item in data["mapping"]["records"]
    }

    configs = reference_configuration(
        data["reference_evidence"]
    )

    weights = reference_weights(
        data["catalogues"]
    )

    require(len(register) == 8,
            "Expected eight evaluable sessions")

    require(len(mapping) == 8,
            "Expected eight custodian records")

    require(len(invalid) == 12,
            "Expected twelve invalid sessions")

    valid_ids = {
        item["session_id"]
        for item in register
    }

    invalid_ids = {
        item["session_id"]
        for item in invalid
    }

    require(
        len(valid_ids) == 8,
        "Duplicate valid session"
    )

    require(
        len(invalid_ids) == 12,
        "Duplicate invalid session"
    )

    require(
        not valid_ids.intersection(invalid_ids),
        "Valid and invalid sessions overlap"
    )

    sessions = []
    distribution = Counter()

    for record in register:

        review_id = record["review_id"]

        custodian = mapping[review_id]

        require(
            record["session_id"]
            == custodian["session_id"],
            "Session mapping mismatch"
        )

        require(
            record["detection_sha256"]
            == custodian["detection_sha256"],
            "Detection provenance mismatch"
        )

        decisions = record["qualitative_decisions"]

        detection_ids = [
            item["detected_gap_id"]
            for item in decisions
        ]

        require(
            len(detection_ids) == len(set(detection_ids)),
            "Duplicate detection identifier"
        )

        distribution.update(
            item["status"]
            for item in decisions
        )

        session = {
            "review_id": review_id,
            "session_id": record["session_id"],
            "treatment": custodian["treatment"],
            "block": custodian["block"],
            "configurations": {}
        }

        for name in ("A", "A-S", "B"):

            session["configurations"][name] = (
                calculate_configuration(
                    decisions,
                    configs[name],
                    weights
                )
            )

        sessions.append(session)

    aggregates = {}

    for treatment in ("GD0", "GD1"):

        group = [
            s for s in sessions
            if s["treatment"] == treatment
        ]

        invalid_count = sum(
            s["treatment"] == treatment
            for s in invalid
        )

        attempted = len(group) + invalid_count

        aggregate = {
            "attempted_sessions": attempted,
            "evaluable_sessions": len(group),
            "invalid_sessions": invalid_count,
            "structural_completion_rate":
                divide(len(group), attempted),
            "configurations": {}
        }

        for name in ("A", "A-S", "B"):

            records = [
                s["configurations"][name]
                for s in group
            ]

            totals = {
                key: sum(r[key] for r in records)
                for key in (
                    "N_pred", "N_ref", "TP",
                    "FP_closed", "FN", "VN"
                )
            }

            macro = {
                key: summarise([
                    r[key] for r in records
                ])
                for key in (
                    "GDP", "GDR", "GDF1", "CWGR"
                )
            }

            micro_precision = divide(
                totals["TP"], totals["N_pred"]
            )

            micro_recall = divide(
                totals["TP"], totals["N_ref"]
            )

            aggregate["configurations"][name] = {
                "totals": totals,
                "macro": macro,
                "micro": {
                    "GDP": micro_precision,
                    "GDR": micro_recall,
                    "GDF1": f1(
                        micro_precision,
                        micro_recall
                    )
                }
            }

        aggregates[treatment] = aggregate

    verification = []

    def check(label, actual, expected):

        verification.append({
            "check": label,
            "computed": actual,
            "expected": expected,
            "passed": compare(actual, expected)
        })

    expected_sessions = {
        item["session_id"]: item
        for item in archived["sessions"]
    }

    # Exact archived session-level verification.

    for session in sessions:

        sid = session["session_id"]

        expected = expected_sessions[sid]

        for name in ("A", "A-S", "B"):

            actual = session["configurations"][name]

            target = expected["configurations"][name]

            for metric in (
                "N_pred", "N_ref", "TP",
                "FP_closed", "FN", "VN",
                "GDP", "GDR", "GDF1", "CWGR"
            ):

                check(
                    f"{sid}/{name}/{metric}",
                    actual[metric],
                    target[metric]
                )

    check(
        "adjudication_distribution",
        dict(distribution),
        archived["adjudication_distribution"]
    )

    for treatment in ("GD0", "GD1"):

        aggregate = aggregates[treatment]

        expected = archived[
            "treatment_aggregates"
        ][treatment]

        check(
            f"{treatment}/attempted",
            aggregate["attempted_sessions"],
            expected["planned_sessions"]
        )

        check(
            f"{treatment}/evaluable",
            aggregate["evaluable_sessions"],
            expected["evaluable_sessions"]
        )

        check(
            f"{treatment}/structural_completion",
            aggregate["structural_completion_rate"],
            expected["structural_completion_rate"]
        )

    # Additional frozen manuscript targets.

    targets = {
        "GD0": {
            "A": 0.3263,
            "A-S": 0.3556,
            "B": 0.3056
        },
        "GD1": {
            "A": 0.3235,
            "A-S": 0.3521,
            "B": 0.2982
        }
    }

    for treatment, configurations in targets.items():

        for name, target in configurations.items():

            calculated = aggregates[treatment][
                "configurations"
            ][name]["macro"]["GDF1"]["mean"]

            check(
                f"{treatment}/{name}/macro_GDF1",
                round(calculated, 4),
                target
            )

    passed = all(
        item["passed"]
        for item in verification
    )

    result = {
        "project": "INTENT-AI",
        "publication": "Foundational-01",
        "evaluation_dimension": "ED2",
        "source_campaign": "EP003_C002",
        "reproduction_version": "0.1.1",

        "scope": "PRIMARY_CLOSED_REFERENCE_METRICS",

        "source_checksums": {
            key: sha256(path)
            for key, path in paths.items()
        },

        "reference_weights": weights,
        "reference_configurations": configs,

        "adjudication_distribution":
            dict(distribution),

        "sessions": sessions,
        "treatment_aggregates": aggregates,

        "verification": verification,

        "additional_llm_requests": 0,
        "independent_semantic_validation": False,
        "formal_five_criterion_rubric_validated": False,
        "original_evaluation_engine_executed": False,

        "verification_status":
            "PASS" if passed else "FAIL"
    }

    output.parent.mkdir(
        parents=True, exist_ok=True
    )

    with output.open("x", encoding="utf-8") as handle:

        json.dump(result, handle, indent=2)

        handle.write("\n")

    print()
    print("INTENT-AI Foundational-01")
    print("ED2 Computational Reproduction")
    print("-" * 70)

    print(
        f"{'Treatment':12}"
        f"{'Config':8}"
        f"{'GDP':>10}"
        f"{'GDR':>10}"
        f"{'GDF1':>10}"
        f"{'CWGR':>10}"
    )

    def fmt(value):
        return "N/A" if value is None else f"{value:.4f}"

    for treatment, aggregate in aggregates.items():

        for name, config in aggregate[
            "configurations"
        ].items():

            macro = config["macro"]

            values = [
                fmt(macro[key]["mean"])
                for key in (
                    "GDP", "GDR", "GDF1", "CWGR"
                )
            ]

            print(
                f"{treatment:12}{name:8}"
                + "".join(f"{v:>10}" for v in values)
            )

    print()
    print("Adjudication distribution:")

    for status, count in sorted(distribution.items()):
        print(f"  {status}: {count}")

    print()
    print("Structural completion:")

    for treatment, aggregate in aggregates.items():

        print(
            f"  {treatment}: "
            f"{aggregate['evaluable_sessions']}/"
            f"{aggregate['attempted_sessions']}"
        )

    failed = [
        item for item in verification
        if not item["passed"]
    ]

    print()
    print("Verification checks:", len(verification))
    print("Passed:", len(verification) - len(failed))
    print("Failed:", len(failed))

    for item in failed:

        print(
            "FAIL:",
            item["check"],
            "computed =", item["computed"],
            "expected =", item["expected"]
        )

    print()
    print("Additional LLM requests: 0")
    print("Independent semantic validation: NO")
    print("Output:", output)
    print("Verification:", result["verification_status"])

    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())

