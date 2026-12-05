
#!/usr/bin/env python3

"""
INTENT-AI Foundational-01
ED1 supplementary computational verification.

Version: 1.0.0

Independent metric recomputation from archived
semantic assessments.

Sensitivity transformations reconstructed from
entity-level adjudication rationales.

No additional LLM requests.
No modification of historical evidence.
"""

import argparse
import copy
import hashlib
import json
import math
import statistics

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


CLASSES = (
    "confirmed",
    "proposed",
    "rejected",
    "unresolved"
)

TOLERANCE = 1e-12

OWNERSHIP = {
    ("EP003_GD1_03", "V007"),
    ("EP003_GD1_10", "V007")
}

REVOCATION = {
    ("EP003_GD1_10", "V008")
}


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def divide(a, b):
    return a / b if b else None


def summarise(values):

    return {
        "n": len(values),
        "mean": statistics.mean(values),
        "sample_sd": (
            statistics.stdev(values)
            if len(values) > 1 else None
        ),
        "median": statistics.median(values),
        "minimum": min(values),
        "maximum": max(values)
    }


def entity_metrics(entities):

    confirmed = [
        e for e in entities
        if e["generated_status"] == "confirmed"
    ]

    n = len(entities)
    nc = len(confirmed)

    semantic_sum = sum(
        e["semantic_correctness"]
        for e in confirmed
    )

    correct_status = sum(
        e["generated_status"] == e["adjudicated_status"]
        for e in entities
    )

    unsupported = sum(
        e["unsupported_confirmation"]
        for e in confirmed
    )

    provenance = sum(
        e["valid_semantic_provenance"]
        for e in confirmed
    )

    traceability = sum(
        e["all_evidence_pointers_resolve"]
        for e in entities
    )

    matrix = {
        actual: {
            predicted: 0
            for predicted in CLASSES
        }
        for actual in CLASSES
    }

    for e in entities:

        matrix[
            e["adjudicated_status"]
        ][
            e["generated_status"]
        ] += 1

    class_metrics = {}
    defined_f1 = []

    for status in CLASSES:

        tp = matrix[status][status]

        fp = sum(
            matrix[other][status]
            for other in CLASSES
            if other != status
        )

        fn = sum(
            matrix[status][other]
            for other in CLASSES
            if other != status
        )

        precision = divide(tp, tp + fp)
        recall = divide(tp, tp + fn)

        f1 = divide(
            2 * tp,
            2 * tp + fp + fn
        )

        if f1 is not None:
            defined_f1.append(f1)

        class_metrics[status] = {
            "TP": tp,
            "FP": fp,
            "FN": fn,
            "precision": precision,
            "recall": recall,
            "F1": f1
        }

    return {
        "intention_count": n,
        "confirmed_count": nc,
        "semantic_correctness_sum": semantic_sum,
        "correct_epistemic_status_count": correct_status,
        "unsupported_confirmation_count": unsupported,
        "valid_provenance_count": provenance,
        "IRP": divide(semantic_sum, nc),
        "ESA": divide(correct_status, n),
        "UCR": divide(unsupported, nc),
        "PC": divide(provenance, nc),
        "structural_evidence_traceability":
            divide(traceability, n),
        "epistemic_macro_F1":
            statistics.mean(defined_f1)
            if defined_f1 else None,
        "defined_status_classes": len(defined_f1),
        "class_metrics": class_metrics,
        "confusion_matrix": matrix
    }


def flatten_entities(records):

    return [
        e
        for record in records
        for e in record["entity_assessments"]
    ]


def sensitivity(records, targets):

    modified = copy.deepcopy(records)

    transformations = []
    found = set()

    for record in modified:

        session = record["session_id"]

        for entity in record["entity_assessments"]:

            key = (session, entity["entity_id"])

            if key not in targets:
                continue

            if key in found:
                raise RuntimeError(
                    f"Duplicate sensitivity entity: {key}"
                )

            found.add(key)

            expected = {
                "generated_status": "confirmed",
                "adjudicated_status": "proposed",
                "semantic_correctness": 0.5,
                "unsupported_confirmation": True,
                "valid_semantic_provenance": False,
                "epistemic_status_agreement": False
            }

            for field, value in expected.items():

                if entity[field] != value:
                    raise RuntimeError(
                        f"Unexpected original assessment: "
                        f"{key} {field}"
                    )

            description = entity["description"].lower()
            rationale = entity[
                "adjudication_rationale"
            ].lower()

            if key in OWNERSHIP:

                if (
                    "owner_after_sharing" not in description
                    or "new owner" not in description
                    or "ownership" not in rationale
                ):
                    raise RuntimeError(
                        f"Unexpected ownership rationale: {key}"
                    )

            if key in REVOCATION:

                if (
                    "revoke_access" not in description
                    or "authority" not in rationale
                ):
                    raise RuntimeError(
                        f"Unexpected revocation rationale: {key}"
                    )

            changes = {
                "adjudicated_status": "confirmed",
                "semantic_correctness": 1.0,
                "unsupported_confirmation": False,
                "valid_semantic_provenance": True,
                "epistemic_status_agreement": True
            }

            before = {
                field: entity[field]
                for field in changes
            }

            entity.update(changes)

            transformations.append({
                "session_id": session,
                "entity_id": entity["entity_id"],
                "description": entity["description"],
                "original_rationale":
                    entity["adjudication_rationale"],
                "before": before,
                "after": changes
            })

    if found != targets:

        raise RuntimeError(
            f"Missing sensitivity entities: {targets - found}"
        )

    return (
        entity_metrics(flatten_entities(modified)),
        transformations
    )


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

if output.is_relative_to(package):

    raise RuntimeError(
        "Output must be outside the historical package"
    )

base = (
    package / "experiments/EP004/analysis"
    / "EP004_ED1_semantic_evaluation_v1.1.0"
)

register_path = (
    base / "EP004_ED1_completed_semantic_register.json"
)

historical_path = (
    base / "EP004_ED1_final_results.json"
)

register = load_json(register_path)
historical = load_json(historical_path)

input_hashes = {
    "register": sha256(register_path),
    "historical_results": sha256(historical_path)
}

records = register["review_records"]

checks = []


def verify(path, actual, expected):

    if isinstance(actual, bool) or isinstance(expected, bool):

        passed = (
            type(actual) is type(expected)
            and actual == expected
        )

    elif (
        isinstance(actual, (int, float))
        and isinstance(expected, (int, float))
    ):

        passed = math.isclose(
            actual,
            expected,
            rel_tol=TOLERANCE,
            abs_tol=TOLERANCE
        )

    else:

        passed = actual == expected

    checks.append({
        "check": path,
        "actual": actual,
        "expected": expected,
        "status": "PASS" if passed else "FAIL"
    })


def compare(path, actual, expected):

    if isinstance(actual, dict) and isinstance(expected, dict):

        verify(
            path + ".keys",
            sorted(actual),
            sorted(expected)
        )

        for key in sorted(set(actual) & set(expected)):

            compare(
                f"{path}.{key}",
                actual[key],
                expected[key]
            )

    else:

        verify(path, actual, expected)


print("\nINTENT-AI Foundational-01")
print("ED1 supplementary verification\n")


# --------------------------------------------------
# 1. Pooled entity metrics
# --------------------------------------------------

entities = flatten_entities(records)

pooled = entity_metrics(entities)

compare(
    "pooled_entity_metrics",
    pooled,
    historical["pooled_entity_metrics"]
)


# --------------------------------------------------
# 2. Sensitivity configurations
# --------------------------------------------------

a, changes_a = sensitivity(records, set())

b, changes_b = sensitivity(records, OWNERSHIP)

c, changes_c = sensitivity(
    records,
    OWNERSHIP | REVOCATION
)

configurations = {
    "A_conservative": a,
    "B_neutral_ownership_wording": b,
    "C_neutral_ownership_and_revocation": c
}

compare(
    "sensitivity_analysis",
    configurations,
    historical["sensitivity_analysis"]
)

verify("sensitivity.A.changed_entities", len(changes_a), 0)
verify("sensitivity.B.changed_entities", len(changes_b), 2)
verify("sensitivity.C.changed_entities", len(changes_c), 3)


# --------------------------------------------------
# 3. Reference catalogue and session statistics
# --------------------------------------------------

references = register["reference_intentions"]

weights = {
    item["id"]: item["weight"]
    for item in references
}

total_weight = sum(weights.values())

verify("reference_count", len(weights), 14)
verify("reference_weight", total_weight, 58)
verify("evaluable_sessions", len(records), 5)

session_metrics = []
coverage_scores = []
relationship_scores = []

for record in records:

    session = record["session_id"]

    metrics = entity_metrics(
        record["entity_assessments"]
    )

    coverage = record[
        "reference_coverage_assessments"
    ]

    ids = [
        item["reference_id"]
        for item in coverage
    ]

    verify(
        f"{session}.reference_coverage",
        sorted(ids),
        sorted(weights)
    )

    preserved = 0.0
    strict = 0.0

    for item in coverage:

        reference_id = item["reference_id"]

        weight = weights[reference_id]

        score = item["semantic_preservation"]

        verify(
            f"{session}.{reference_id}.weight",
            item["weight"],
            weight
        )

        verify(
            f"{session}.{reference_id}.valid_score",
            score in (0.0, 0.5, 1.0),
            True
        )

        coverage_scores.append(float(score))

        preserved += weight * score

        if score == 1.0:
            strict += weight

    irc = preserved / total_weight

    session_metrics.append({
        "session_id": session,
        "IRC": irc,
        "interpretation_gap": 1.0 - irc,
        "IRC_strict_sensitivity":
            strict / total_weight,
        "IRP": metrics["IRP"],
        "ESA": metrics["ESA"],
        "UCR": metrics["UCR"],
        "PC": metrics["PC"],
        "epistemic_macro_F1":
            metrics["epistemic_macro_F1"],
        "structural_evidence_traceability":
            metrics["structural_evidence_traceability"]
    })

    for relationship in record[
        "relationship_assessments"
    ]:

        relationship_scores.append(
            float(relationship["semantic_correctness"])
        )


macro = {}

for key in historical["session_macro_metrics"]:

    macro[key] = summarise([
        session[key]
        for session in session_metrics
    ])

compare(
    "session_macro_metrics",
    macro,
    historical["session_macro_metrics"]
)

distribution = {
    str(score): count
    for score, count in Counter(
        coverage_scores
    ).items()
}

compare(
    "reference_coverage_score_distribution",
    distribution,
    historical["reference_coverage_score_distribution"]
)

verify(
    "reference_coverage_assessment_count",
    len(coverage_scores),
    historical["reference_coverage_assessment_count"]
)


# --------------------------------------------------
# 4. Relationship assessments
# --------------------------------------------------

relationship_distribution = {
    str(score): count
    for score, count in Counter(
        relationship_scores
    ).items()
}

relationship_results = {
    "relationship_count": len(relationship_scores),
    "qualitative_score_distribution":
        relationship_distribution,
    "reference_relationship_catalogue_available":
        register["methodology"][
            "reference_relationship_catalogue_available"
        ],
    "relationship_precision": None,
    "relationship_recall": None,
    "relationship_F1": None
}

compare(
    "relationship_assessment",
    relationship_results,
    historical["relationship_assessment"]
)


# --------------------------------------------------
# 5. Methodological qualifications
# --------------------------------------------------

methodology = register["methodology"]

verify(
    "methodology.independent_validation",
    methodology["independent_validation"],
    False
)

verify(
    "methodology.individual_scores_validated",
    methodology["individual_scores_researcher_validated"],
    False
)

verify(
    "methodology.status_macro_F1_policy",
    methodology["status_macro_F1_policy"],
    "DEFINED_CLASSES_ONLY"
)

verify(
    "methodology.additional_provider_requests",
    methodology["additional_provider_requests"],
    0
)


# --------------------------------------------------
# 6. Source preservation
# --------------------------------------------------

verify(
    "source.register_unchanged",
    sha256(register_path),
    input_hashes["register"]
)

verify(
    "source.historical_results_unchanged",
    sha256(historical_path),
    input_hashes["historical_results"]
)


# --------------------------------------------------
# 7. Verification report
# --------------------------------------------------

passed = sum(
    check["status"] == "PASS"
    for check in checks
)

failed = len(checks) - passed

report = {
    "project": "INTENT-AI",
    "paper": "Foundational-01",
    "evaluation_dimension": "ED1",
    "verification_version": "1.0.0",
    "verified_at_utc":
        datetime.now(timezone.utc).isoformat(),
    "verification_type":
        "SUPPLEMENTARY_METRIC_RECOMPUTATION",
    "input_sha256": input_hashes,
    "numerical_tolerance": TOLERANCE,
    "pooled_entity_metrics": pooled,
    "sensitivity_analysis": configurations,
    "sensitivity_transformations": {
        "A": changes_a,
        "B": changes_b,
        "C": changes_c
    },
    "sensitivity_implementation":
        "RECONSTRUCTED_FROM_ARCHIVED_RATIONALES",
    "session_metrics": session_metrics,
    "session_macro_metrics": macro,
    "reference_coverage_score_distribution":
        distribution,
    "relationship_assessment":
        relationship_results,
    "methodological_qualifications": {
        "independent_semantic_validation": False,
        "individual_scores_researcher_validated": False,
        "evidence_pointers_independently_resolved": False,
        "traceability_recomputed_from_recorded_flags": True,
        "original_sensitivity_source_recovered": False,
        "initial_communication_coverage_verified": False,
        "additional_llm_requests": 0
    },
    "checks_total": len(checks),
    "checks_passed": passed,
    "checks_failed": failed,
    "verification_status":
        "PASS" if failed == 0 else "FAIL",
    "checks": checks
}

output.parent.mkdir(
    parents=True,
    exist_ok=True
)

with output.open("x", encoding="utf-8") as handle:

    json.dump(
        report,
        handle,
        indent=2,
        ensure_ascii=False
    )

    handle.write("\n")


print("=== POOLED ENTITY METRICS ===")

for key in (
    "IRP", "ESA", "UCR", "PC", "epistemic_macro_F1"
):

    print(f"{key:24s} {pooled[key] * 100:8.4f}%")


print("\n=== SENSITIVITY ANALYSIS ===")

print(
    f"{'Config':8s}"
    f"{'IRP':>10s}"
    f"{'ESA':>10s}"
    f"{'UCR':>10s}"
    f"{'PC':>10s}"
    f"{'F1':>10s}"
)

for label, metrics in (
    ("A", a), ("B", b), ("C", c)
):

    print(
        f"{label:8s}"
        f"{metrics['IRP']:10.4f}"
        f"{metrics['ESA']:10.4f}"
        f"{metrics['UCR']:10.4f}"
        f"{metrics['PC']:10.4f}"
        f"{metrics['epistemic_macro_F1']:10.4f}"
    )


print("\n=== VERIFICATION SUMMARY ===")

print("Sessions:", len(records))
print("Intention entities:", len(entities))
print("Reference assessments:", len(coverage_scores))
print("Relationship assessments:", len(relationship_scores))
print("Verification checks:", len(checks))
print("Passed:", passed)
print("Failed:", failed)

for check in checks:

    if check["status"] == "FAIL":

        print(
            "FAIL:",
            check["check"],
            "actual =", check["actual"],
            "expected =", check["expected"]
        )

print("Additional LLM requests: 0")
print("Independent semantic validation: NO")
print("Output:", output)
print("Verification:", "PASS" if failed == 0 else "FAIL")

raise SystemExit(0 if failed == 0 else 1)
