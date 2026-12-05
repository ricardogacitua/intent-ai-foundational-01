#!/usr/bin/env python3

"""Verify numerical correspondence with manuscript claims."""

import argparse
import hashlib
import json
import math

from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path


VERSION = "0.2.1"


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def resolve(data, path):

    for component in path:

        if isinstance(data, list):
            data = data[int(component)]
        else:
            data = data[component]

    return data


def rounded(value, decimals):

    number = Decimal(str(value))
    quantum = Decimal("1").scaleb(-decimals)

    return number.quantize(
        quantum,
        rounding=ROUND_HALF_UP
    )


def evaluate(claim, sources):

    result = dict(claim)

    try:

        source = sources[claim["source"]]

        value = resolve(
            source,
            claim["path"]
        )

        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(
                "Source is not a finite numerical value"
            )

        scaled = (
            Decimal(str(value))
            * Decimal(str(claim["scale"]))
        )

        actual = rounded(
            scaled,
            claim["decimal_places"]
        )

        expected = rounded(
            claim["expected"],
            claim["decimal_places"]
        )

        result.update({
            "source_value": value,
            "scaled_value": float(scaled),
            "rounded_value": str(actual),
            "expected_rounded": str(expected),
            "difference": float(
                scaled - Decimal(str(claim["expected"]))
            ),
            "status": (
                "PASS" if actual == expected else "FAIL"
            )
        })

    except (
        KeyError,
        IndexError,
        TypeError,
        ValueError
    ) as error:

        result.update({
            "status": "NOT_VERIFIED",
            "reason": str(error)
        })

    return result


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--integration",
        required=True,
        type=Path
    )

    parser.add_argument(
        "--claims",
        required=True,
        type=Path
    )

    parser.add_argument(
        "--output",
        required=True,
        type=Path
    )

    args = parser.parse_args()

    integration = load_json(args.integration)
    register = load_json(args.claims)

    if integration["missing_files"]:
        raise RuntimeError(
            "Integration evidence contains missing reports"
        )

    sources = {}

    for label, report in integration["reports"].items():

        content = report["content"]

        if content.get("verification_status") != "PASS":
            raise RuntimeError(
                f"Source report did not pass: {label}"
            )

        sources[label] = content

    wrappers = integration[
        "ED3_portable_reexecution_reports"
    ]

    regenerated = integration[
        "ED3_regenerated_results"
    ]

    if len(wrappers) != 1 or len(regenerated) != 1:
        raise RuntimeError(
            "Exactly one ED3 wrapper and regenerated "
            "results report must be selected"
        )

    wrapper = wrappers[0]["content"]

    if wrapper["verification_status"] != "PASS":
        raise RuntimeError(
            "ED3 original re-execution did not pass"
        )

    if not wrapper["source_artefacts_unchanged"]:
        raise RuntimeError(
            "ED3 historical source artefacts changed"
        )

    if wrapper["fresh_llm_inference_requested"]:
        raise RuntimeError(
            "Unexpected fresh inference"
        )

    sources["ED3_regenerated"] = (
        regenerated[0]["content"]
    )

    sources["ED3_decisions"] = {
        item["decision_id"]: item
        for item in sources["ED3_principal"]["decisions"]
    }

    # Derived manuscript verification metrics.

    ed2 = sources["ED2_supplementary"]
    weights = sources["ED2_principal"]["reference_weights"]
    frequencies = ed2["reference_detection_frequency"]

    undetected = [
        gap for gap in weights
        if frequencies[gap] == 0
    ]

    total_weight = sum(weights.values())
    undetected_weight = sum(
        weights[gap] for gap in undetected
    )

    smoothing = sources[
        "ED3_regenerated"
    ]["smoothing_sensitivity"]

    configurations = [
        item["primary_metrics"]
        for item in smoothing.values()
    ]

    entropy = [
        item["entropy"]["mean"]
        for item in configurations
    ]

    brier = [
        item["brier_score"]
        for item in configurations
    ]

    accuracy = [
        item["dpa_strict"]
        for item in configurations
    ]

    sources["derived"] = {
        "ED2": {
            "undetected_gap_count": len(undetected),
            "undetected_consequence_weight":
                undetected_weight,
            "total_reference_weight": total_weight,
            "undetected_weight_fraction":
                undetected_weight / total_weight
        },
        "ED3": {
            "smoothing_configuration_count":
                len(configurations),
            "smoothing_entropy_min": min(entropy),
            "smoothing_entropy_max": max(entropy),
            "smoothing_brier_min": min(brier),
            "smoothing_brier_max": max(brier),
            "smoothing_dpa_min": min(accuracy),
            "smoothing_dpa_max": max(accuracy)
        }
    }

    sources["ED3_secondary_probabilities"] = {}

    print("=== SECONDARY DECISION PROBABILITIES ===")

    for decision, item in sorted(
        sources["ED3_decisions"].items()
    ):

        ranked = sorted(
            item["probabilities"].items(),
            key=lambda pair: pair[1],
            reverse=True
        )

        if len(ranked) < 2:
            continue

        alternative, probability = ranked[1]

        sources["ED3_secondary_probabilities"][
            decision
        ] = probability

        print(
            decision,
            alternative,
            f"{probability * 100:.4f}%"
        )

    print()

    results = [
        evaluate(claim, sources)
        for claim in register["claims"]
    ]

    counts = Counter(
        result["status"]
        for result in results
    )

    dimensions = {}

    for dimension in ("ED1", "ED2", "ED3"):

        dimensions[dimension] = dict(Counter(
            result["status"]
            for result in results
            if result["dimension"] == dimension
        ))

    pending = register.get("pending_claims", [])

    if counts["FAIL"]:
        status = "FAIL"

    elif counts["NOT_VERIFIED"] or pending:
        status = "INCOMPLETE"

    else:
        status = "PASS"

    report = {
        "project": "INTENT-AI",
        "paper": "Foundational-01",
        "verification_version": VERSION,
        "verification_type":
            "MANUSCRIPT_NUMERICAL_CORRESPONDENCE",
        "verified_at_utc":
            datetime.now(timezone.utc).isoformat(),
        "integration_sha256":
            sha256(args.integration),
        "claims_register_sha256":
            sha256(args.claims),
        "rounding_policy": "DECIMAL_HALF_UP",
        "registered_claims": len(results),
        "claims_passed": counts["PASS"],
        "claims_failed": counts["FAIL"],
        "claims_not_verified":
            counts["NOT_VERIFIED"],
        "pending_audit_items": pending,
        "dimension_summary": dimensions,
        "independent_semantic_validation": False,
        "independent_experimental_replication": False,
        "additional_llm_requests": 0,
        "verification_status": status,
        "claim_results": results
    }

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with args.output.open(
        "x", encoding="utf-8"
    ) as handle:

        json.dump(report, handle, indent=2)
        handle.write("\n")

    print("INTENT-AI Foundational-01")
    print("Manuscript numerical correspondence")
    print()

    for dimension, summary in dimensions.items():
        print(dimension, summary)

    print()
    print("=== DISCREPANCIES AND UNRESOLVED CLAIMS ===")

    for result in results:

        if result["status"] != "PASS":

            print(
                result["status"],
                result["metric"],
                "expected=", result["expected"],
                "actual=", result.get(
                    "rounded_value", "N/A"
                ),
                result.get("reason", "")
            )

    print()
    print("=== VERIFICATION SUMMARY ===")
    print("Registered claims:", len(results))
    print("Passed:", counts["PASS"])
    print("Failed:", counts["FAIL"])
    print("Not verified:", counts["NOT_VERIFIED"])
    print("Pending audit items:", len(pending))
    print("Additional LLM requests: 0")
    print("Output:", args.output)
    print("Verification:", status)

    return {
        "PASS": 0,
        "FAIL": 1,
        "INCOMPLETE": 2
    }[status]


if __name__ == "__main__":
    raise SystemExit(main())
