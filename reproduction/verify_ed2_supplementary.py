
#!/usr/bin/env python3

"""
INTENT-AI Foundational-01
ED2 supplementary computational verification.

Version: 1.0.0

Recomputes archived qualitative adjudication metrics,
treatment aggregates, resource statistics and
structural failure characterisation.

No additional LLM requests.
No modification of historical evidence.
Standard library only.
"""

import argparse
import hashlib
import json
import math
import statistics

from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


TOLERANCE = 1e-12

TREATMENTS = ("GD0", "GD1")

CONFIGURATIONS = {
    "A": {f"G{i:03d}" for i in range(1, 9)},
    "A-S": {
        f"G{i:03d}" for i in range(1, 9)
        if i != 5
    },
    "B": {f"G{i:03d}" for i in range(1, 14)}
}

RESOURCE_FIELDS = (
    "prompt_tokens",
    "completion_tokens",
    "reasoning_tokens",
    "total_tokens",
    "elapsed_seconds"
)

METRIC_FIELDS = (
    "GDP",
    "GDR",
    "GDF1",
    "GDP_adjudicated",
    "CWGR"
)

COUNT_FIELDS = (
    "N_pred",
    "N_ref",
    "TP",
    "FP_closed",
    "FN",
    "VN"
)

DELEGATED_REFERENCE = {"D009", "D010"}


def sha256(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def ratio(a, b):

    return a / b if b else 0.0


def summarise(values):

    values = [
        value for value in values
        if value is not None
    ]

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
        "Output must be outside historical package"
    )

if output.exists():

    raise FileExistsError(output)

base = package / "experiments/EP003/analysis"

input_paths = {}
input_hashes = {}
checks = []


def load(filename):

    matches = sorted(base.rglob(filename))

    if len(matches) != 1:

        raise RuntimeError(
            f"Expected exactly one {filename}; "
            f"found {len(matches)}"
        )

    path = matches[0]

    input_paths[filename] = path
    input_hashes[filename] = sha256(path)

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def verify(name, actual, expected):

    if (
        isinstance(actual, bool)
        or isinstance(expected, bool)
    ):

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
        "check": name,
        "actual": actual,
        "expected": expected,
        "status": "PASS" if passed else "FAIL"
    })


def compare(name, actual, expected):

    if (
        isinstance(actual, dict)
        and isinstance(expected, dict)
    ):

        verify(
            name + ".keys",
            sorted(actual),
            sorted(expected)
        )

        for key in sorted(
            set(actual) & set(expected)
        ):

            compare(
                f"{name}.{key}",
                actual[key],
                expected[key]
            )

    elif (
        isinstance(actual, list)
        and isinstance(expected, list)
    ):

        verify(
            name + ".length",
            len(actual),
            len(expected)
        )

        for index, (a, b) in enumerate(
            zip(actual, expected)
        ):

            compare(f"{name}[{index}]", a, b)

    else:

        verify(name, actual, expected)


historical = load(
    "EP003_consolidated_analysis.json"
)

register = load(
    "EP003_qualitative_adjudication_register.json"
)

mapping = load(
    "EP003_custodian_mapping.json"
)

reviewer = load(
    "EP003_reviewer_evidence.json"
)

invalid = load(
    "EP003_invalid_output_diagnostics.json"
)

resources = load(
    "EP003_resource_consumption.json"
)

failure_archive = load(
    "EP003_failure_characterisation.json"
)

preparation = load(
    "EP003_evidence_preparation_report.json"
)

catalogues = load(
    "EP003_reference_catalogues.json"
)


# --------------------------------------------------
# 1. Historical reference weights
# --------------------------------------------------

consequence_catalogue = catalogues["catalogues"][
    "reference/reference_consequences.json"
]["content"]

consequences = consequence_catalogue[
    "consequences"
]

decision_weights = {}

for item in consequences:

    decision = item["decision_id"]

    decision_weights[decision] = max(
        decision_weights.get(decision, 0),
        item["total_loss"]
    )

gap_catalogue = catalogues["catalogues"][
    "reference/reference_gaps.json"
]["content"]

if isinstance(gap_catalogue, dict):

    gap_catalogue = gap_catalogue["gaps"]

gap_weights = {
    item["id"]: decision_weights[
        item["decision_id"]
    ]
    for item in gap_catalogue
}

verify(
    "reference.configuration_A_weight",
    sum(
        gap_weights[g]
        for g in CONFIGURATIONS["A"]
    ),
    74
)

verify(
    "reference.configuration_AS_weight",
    sum(
        gap_weights[g]
        for g in CONFIGURATIONS["A-S"]
    ),
    66
)


# --------------------------------------------------
# 2. Provenance and campaign correspondence
# --------------------------------------------------

for filename, field in (
    (
        "EP003_reviewer_evidence.json",
        "reviewer_evidence_sha256"
    ),
    (
        "EP003_custodian_mapping.json",
        "custodian_mapping_sha256"
    )
):

    verify(
        f"provenance.{field}",
        input_hashes[filename],
        historical[field]
    )

    verify(
        f"preparation.{field}",
        input_hashes[filename],
        preparation[field]
    )

mapping_by_review = {
    row["review_id"]: row
    for row in mapping["records"]
}

reviewer_by_id = {
    row["review_id"]: row
    for row in reviewer["review_records"]
}

resource_by_session = {
    row["session_id"]: row
    for row in resources
}

historical_by_session = {
    row["session_id"]: row
    for row in historical["sessions"]
}

valid_ids = {
    row["session_id"]
    for row in resources
    if row["status"] == "VALID_OUTPUT"
}

invalid_ids = {
    row["session_id"]
    for row in invalid
}

verify("campaign.resource_records", len(resources), 20)

verify(
    "campaign.unique_resource_records",
    len(resource_by_session),
    len(resources)
)

verify(
    "campaign.valid_session_ids",
    sorted(valid_ids),
    sorted(row["session_id"] for row in register)
)

verify(
    "campaign.invalid_session_ids",
    sorted(invalid_ids),
    sorted(
        row["session_id"]
        for row in resources
        if row["status"] == "INVALID_OUTPUT"
    )
)

verify(
    "campaign.valid_invalid_disjoint",
    not bool(valid_ids & invalid_ids),
    True
)

verify(
    "campaign.review_records",
    len(register),
    preparation["review_records_prepared"]
)

verify(
    "campaign.review_ids",
    sorted(mapping_by_review),
    sorted(reviewer_by_id)
)

verify(
    "campaign.planned_design",
    sorted(
        (r["treatment"], r["block"])
        for r in resources
    ),
    sorted(
        (treatment, block)
        for treatment in TREATMENTS
        for block in range(1, 11)
    )
)


# --------------------------------------------------
# 3. Independent session metric calculations
# --------------------------------------------------

def configuration_metrics(decisions, label):

    reference = CONFIGURATIONS[label]

    full = {
        item["target"]
        for item in decisions
        if item["status"] == "FULL_MATCH"
    }

    novel = {
        item["target"]
        for item in decisions
        if item["status"] == "VALID_OUT_OF_REFERENCE"
    }

    matched = full & reference

    valid_novel = novel | (full - reference)

    n_pred = len(decisions)
    n_ref = len(reference)
    tp = len(matched)
    vn = len(valid_novel)

    weighted_recall = None

    if label != "B":

        weighted_recall = ratio(
            sum(gap_weights[g] for g in matched),
            sum(gap_weights[g] for g in reference)
        )

    return {
        "N_pred": n_pred,
        "N_ref": n_ref,
        "TP": tp,
        "FP_closed": n_pred - tp,
        "FN": n_ref - tp,
        "VN": vn,
        "GDP": ratio(tp, n_pred),
        "GDR": ratio(tp, n_ref),
        "GDF1": ratio(2 * tp, n_pred + n_ref),
        "GDP_adjudicated": ratio(tp + vn, n_pred),
        "CWGR": weighted_recall
    }


sessions = []

distribution = Counter()
reference_frequency = Counter()
novel_frequency = Counter()
category_counts = Counter()

for record in register:

    review_id = record["review_id"]
    session_id = record["session_id"]

    custodian = mapping_by_review[review_id]
    resource = resource_by_session[session_id]

    verify(
        f"{session_id}.custodian_session",
        custodian["session_id"],
        session_id
    )

    verify(
        f"{session_id}.detection_sha256",
        record["detection_sha256"],
        custodian["detection_sha256"]
    )

    verify(
        f"{session_id}.treatment",
        custodian["treatment"],
        resource["treatment"]
    )

    verify(
        f"{session_id}.block",
        custodian["block"],
        resource["block"]
    )

    decisions = record["qualitative_decisions"]

    verify(
        f"{session_id}.unique_prediction_ids",
        len({
            d["detected_gap_id"]
            for d in decisions
        }),
        len(decisions)
    )

    full = {
        d["target"]
        for d in decisions
        if d["status"] == "FULL_MATCH"
    }

    novel = {
        d["target"]
        for d in decisions
        if d["status"] == "VALID_OUT_OF_REFERENCE"
    }

    reference_frequency.update(full)
    novel_frequency.update(novel)

    for decision in decisions:

        distribution[decision["status"]] += 1

        agreement = decision["category_agreement"]

        if agreement is True:

            category_counts["agreement"] += 1

        elif agreement is False:

            category_counts["disagreement"] += 1

        else:

            category_counts["not_assessed"] += 1

    delegation = record["delegation_assessments"]

    ndd = len(delegation)
    cdd = 0
    idd = 0
    udd = 0

    for targets in delegation.values():

        target_set = set(targets)

        if not target_set:

            udd += 1

        elif target_set <= DELEGATED_REFERENCE:

            cdd += 1

        else:

            idd += 1

    session = {
        "review_id": review_id,
        "session_id": session_id,
        "treatment": custodian["treatment"],
        "block": custodian["block"],
        "matched_reference_gaps": sorted(full),
        "novel_gaps": sorted(novel),
        "NDD": ndd,
        "CDD": cdd,
        "IDD": idd,
        "UDD": udd,
        "DCRR": ratio(
            len(
                {
                    target
                    for targets in delegation.values()
                    for target in targets
                } & DELEGATED_REFERENCE
            ),
            len(DELEGATED_REFERENCE)
        ),
        "DCER": ratio(idd, ndd),
        "configurations": {
            label: configuration_metrics(
                decisions, label
            )
            for label in CONFIGURATIONS
        }
    }

    # The historical DCRR uses correct detected
    # delegations divided by detected delegations,
    # including zero when none were detected.
    session["DCRR"] = ratio(cdd, ndd)

    compare(
        f"session.{session_id}",
        session,
        historical_by_session[session_id]
    )

    sessions.append(session)

compare(
    "adjudication_distribution",
    dict(distribution),
    historical["adjudication_distribution"]
)

frequency = {
    gap: reference_frequency[gap]
    for gap in sorted(CONFIGURATIONS["B"])
}

compare(
    "reference_detection_frequency",
    frequency,
    historical["reference_detection_frequency"]
)


# --------------------------------------------------
# 4. Treatment-level aggregation
# --------------------------------------------------

def aggregate(group, planned):

    result = {
        "planned_sessions": planned,
        "evaluable_sessions": len(group),
        "missing_semantic_outcomes":
            planned - len(group),
        "structural_completion_rate":
            ratio(len(group), planned),
        "DCRR": summarise([
            s["DCRR"] for s in group
        ]),
        "DCER": summarise([
            s["DCER"] for s in group
        ]),
        "configurations": {}
    }

    for label in CONFIGURATIONS:

        rows = [
            session["configurations"][label]
            for session in group
        ]

        totals = {
            field: sum(row[field] for row in rows)
            for field in COUNT_FIELDS
        }

        macro = {
            field: summarise([
                row[field] for row in rows
            ])
            for field in METRIC_FIELDS
        }

        tp = totals["TP"]
        vn = totals["VN"]
        npred = totals["N_pred"]
        nref = totals["N_ref"]

        micro = {
            "GDP": ratio(tp, npred),
            "GDR": ratio(tp, nref),
            "GDF1": ratio(2 * tp, npred + nref),
            "GDP_adjudicated":
                ratio(tp + vn, npred),
            "CWGR": macro["CWGR"]["mean"]
        }

        result["configurations"][label] = {
            "totals": totals,
            "macro": macro,
            "micro": micro
        }

    return result


aggregates = {}

for treatment in TREATMENTS:

    group = [
        session for session in sessions
        if session["treatment"] == treatment
    ]

    planned = sum(
        row["treatment"] == treatment
        for row in resources
    )

    aggregates[treatment] = aggregate(
        group, planned
    )

aggregates["POOLED"] = aggregate(
    sessions, len(resources)
)

compare(
    "treatment_aggregates",
    aggregates,
    historical["treatment_aggregates"]
)


# --------------------------------------------------
# 5. Descriptive treatment contrasts
# --------------------------------------------------

contrasts = {}

for label in CONFIGURATIONS:

    contrasts[label] = {}

    for field in METRIC_FIELDS:

        gd0 = aggregates["GD0"][
            "configurations"
        ][label]["macro"][field]["mean"]

        gd1 = aggregates["GD1"][
            "configurations"
        ][label]["macro"][field]["mean"]

        contrasts[label][field] = (
            gd1 - gd0
            if gd0 is not None and gd1 is not None
            else None
        )

compare(
    "descriptive_treatment_contrasts",
    contrasts,
    historical["descriptive_treatment_contrasts"]
)


# --------------------------------------------------
# 6. Complete randomised blocks
# --------------------------------------------------

by_block = {}

for session in sessions:

    block = session["block"]

    by_block.setdefault(block, {})[
        session["treatment"]
    ] = session

complete_blocks = []

for block, pair in sorted(by_block.items()):

    if set(pair) != set(TREATMENTS):

        continue

    gd0 = pair["GD0"][
        "configurations"
    ]["A"]["GDF1"]

    gd1 = pair["GD1"][
        "configurations"
    ]["A"]["GDF1"]

    complete_blocks.append({
        "block": block,
        "GD0_GDF1": gd0,
        "GD1_GDF1": gd1,
        "difference": gd1 - gd0
    })

compare(
    "complete_block_comparisons",
    complete_blocks,
    historical["complete_block_comparisons"]
)

verify(
    "preparation.complete_randomised_blocks",
    [row["block"] for row in complete_blocks],
    preparation["complete_randomised_blocks"]
)


# --------------------------------------------------
# 7. Resource consumption
# --------------------------------------------------

resource_statistics = {}

for treatment in TREATMENTS:

    group = [
        row for row in resources
        if row["treatment"] == treatment
    ]

    resource_statistics[treatment] = {
        field: summarise([
            row[field] for row in group
        ])
        for field in RESOURCE_FIELDS
    }

    for row in group:

        verify(
            f"resource.{row['session_id']}.total_tokens",
            row["total_tokens"],
            row["prompt_tokens"]
            + row["completion_tokens"]
        )

compare(
    "resource_consumption",
    resource_statistics,
    historical["resource_consumption"]
)

resource_overhead = {}

for field in RESOURCE_FIELDS:

    baseline = resource_statistics[
        "GD0"
    ][field]["mean"]

    treatment = resource_statistics[
        "GD1"
    ][field]["mean"]

    resource_overhead[field] = (
        ratio(treatment - baseline, baseline)
    )


# --------------------------------------------------
# 8. Structural failure characterisation
# --------------------------------------------------

def error_family(error):

    if error.startswith(
        "INVALID_EVIDENCE_LOCATION:"
    ):

        return "EVIDENCE_LOCATION"

    if error.startswith("SCHEMA:"):

        return "SCHEMA_CONSTRAINT"

    raise RuntimeError(
        f"Unrecognised diagnostic: {error}"
    )


failures = {}

for treatment in TREATMENTS:

    group = [
        row for row in invalid
        if row["treatment"] == treatment
    ]

    occurrences = Counter()
    affected = Counter()

    for row in group:

        families = [
            error_family(error)
            for error in row["errors"]
        ]

        occurrences.update(families)
        affected.update(set(families))

    failures[treatment] = {
        "invalid_sessions": len(group),
        "error_occurrences": dict(occurrences),
        "affected_sessions_by_error_family":
            dict(affected)
    }

compare(
    "failure_characterisation",
    failures,
    historical["failure_characterisation"]
)

compare(
    "preparation.failure_characterisation",
    failures,
    preparation["failure_characterisation"]
)

# Compare the separate failure archive when its
# top-level schema corresponds to the aggregates.

failure_archive_compared = False

if isinstance(failure_archive, dict):

    if set(TREATMENTS) <= set(failure_archive):

        compare(
            "separate_failure_archive",
            failures,
            {
                treatment: failure_archive[treatment]
                for treatment in TREATMENTS
            }
        )

        failure_archive_compared = True

    elif "failure_characterisation" in failure_archive:

        compare(
            "separate_failure_archive",
            failures,
            failure_archive["failure_characterisation"]
        )

        failure_archive_compared = True


# --------------------------------------------------
# 9. Methodological qualifications
# --------------------------------------------------

for field in (
    "formal_five_criterion_rubric_validated",
    "original_evaluation_engine_executed",
    "independent_semantic_validation",
    "original_outputs_modified"
):

    verify(
        f"methodology.{field}",
        historical[field],
        False
    )

verify(
    "methodology.additional_provider_requests",
    historical["additional_provider_requests"],
    0
)

verify(
    "methodology.analysis_status",
    historical["analysis_status"],
    "QUALITATIVE_APPROVAL_BASED"
)

verify(
    "preparation.masking_status",
    preparation["masking_status"],
    "PARTIALLY_MASKED"
)

verify(
    "preparation.empirical_observations",
    len(resources),
    preparation["empirical_observations"]
)

verify(
    "preparation.structurally_valid_observations",
    len(sessions),
    preparation["structurally_valid_observations"]
)

verify(
    "preparation.invalid_observations",
    len(invalid),
    preparation["invalid_observations"]
)


# --------------------------------------------------
# 10. Source preservation
# --------------------------------------------------

for filename, path in input_paths.items():

    verify(
        f"source_unchanged.{filename}",
        sha256(path),
        input_hashes[filename]
    )


# --------------------------------------------------
# 11. Supplementary descriptive observations
# --------------------------------------------------

category_assessed = (
    category_counts["agreement"]
    + category_counts["disagreement"]
)

category_results = {
    "agreement": category_counts["agreement"],
    "disagreement": category_counts["disagreement"],
    "not_assessed": category_counts["not_assessed"],
    "assessed_predictions": category_assessed,
    "agreement_rate": ratio(
        category_counts["agreement"],
        category_assessed
    )
}

delegation_totals = {
    treatment: {
        field: sum(
            session[field]
            for session in sessions
            if (
                treatment == "POOLED"
                or session["treatment"] == treatment
            )
        )
        for field in ("NDD", "CDD", "IDD", "UDD")
    }
    for treatment in (*TREATMENTS, "POOLED")
}


# --------------------------------------------------
# 12. Verification report
# --------------------------------------------------

passed = sum(
    check["status"] == "PASS"
    for check in checks
)

failed = len(checks) - passed

report = {
    "project": "INTENT-AI",
    "paper": "Foundational-01",
    "evaluation_dimension": "ED2",
    "verification_version": "1.0.0",
    "verified_at_utc":
        datetime.now(timezone.utc).isoformat(),
    "verification_type":
        "SUPPLEMENTARY_METRIC_RECOMPUTATION",
    "numerical_tolerance": TOLERANCE,
    "input_sha256": input_hashes,
    "sessions": sessions,
    "adjudication_distribution":
        dict(distribution),
    "reference_detection_frequency":
        frequency,
    "treatment_aggregates": aggregates,
    "descriptive_treatment_contrasts":
        contrasts,
    "complete_block_comparisons":
        complete_blocks,
    "resource_consumption":
        resource_statistics,
    "failure_characterisation": failures,
    "supplementary_descriptive_observations": {
        "category_agreement": category_results,
        "novel_gap_frequency":
            dict(novel_frequency),
        "delegation_totals": delegation_totals,
        "relative_resource_overhead":
            resource_overhead,
        "independent_historical_comparison":
            False
    },
    "methodological_qualifications": {
        "independent_semantic_validation": False,
        "formal_rubric_validated": False,
        "original_evaluation_engine_executed":
            False,
        "reviewer_masking": "PARTIALLY_MASKED",
        "raw_outputs_independently_revalidated":
            False,
        "separate_failure_archive_compared":
            failure_archive_compared,
        "invalid_semantic_outcomes_imputed":
            False,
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
    parents=True, exist_ok=True
)

with output.open("x", encoding="utf-8") as handle:

    json.dump(
        report,
        handle,
        indent=2,
        ensure_ascii=False
    )

    handle.write("\n")


print("\nINTENT-AI Foundational-01")
print("ED2 supplementary verification\n")

print("=== PRIMARY CONFIGURATION A ===")

print(
    f"{'Treatment':12s}"
    f"{'GDP':>10s}"
    f"{'GDR':>10s}"
    f"{'GDF1':>10s}"
    f"{'Adj.GDP':>10s}"
    f"{'CWGR':>10s}"
)

for treatment in (*TREATMENTS, "POOLED"):

    macro = aggregates[treatment][
        "configurations"
    ]["A"]["macro"]

    print(
        f"{treatment:12s}"
        + "".join(
            f"{macro[field]['mean']:10.4f}"
            for field in METRIC_FIELDS
        )
    )

print("\n=== DELEGATION ===")

for treatment in (*TREATMENTS, "POOLED"):

    row = aggregates[treatment]

    print(
        treatment,
        "DCRR =", round(row["DCRR"]["mean"], 4),
        "DCER =", round(row["DCER"]["mean"], 4),
        delegation_totals[treatment]
    )

print("\n=== RESOURCE CONSUMPTION ===")

for treatment in TREATMENTS:

    row = resource_statistics[treatment]

    print(
        treatment,
        "Mean tokens =", row["total_tokens"]["mean"],
        "Mean seconds =",
        round(row["elapsed_seconds"]["mean"], 4)
    )

print(
    "Token overhead:",
    f"{resource_overhead['total_tokens'] * 100:.4f}%"
)

print(
    "Elapsed time overhead:",
    f"{resource_overhead['elapsed_seconds'] * 100:.4f}%"
)

print("\n=== STRUCTURAL FAILURES ===")

for treatment in TREATMENTS:

    print(treatment, failures[treatment])

print("\n=== CATEGORY AGREEMENT ===")
print(category_results)

print("\n=== COMPLETE BLOCKS ===")

for row in complete_blocks:

    print(row)

print("\n=== VERIFICATION SUMMARY ===")

print("Planned sessions:", len(resources))
print("Evaluable sessions:", len(sessions))
print("Invalid sessions:", len(invalid))
print("Gap predictions:", sum(distribution.values()))
print("Complete blocks:", len(complete_blocks))
print(
    "Separate failure archive compared:",
    failure_archive_compared
)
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
