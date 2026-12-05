
#!/usr/bin/env python3

"""
INTENT-AI Foundational-01
Historical B001 v3 benchmark verification.

Version: 1.0.0

Read-only verification of historical benchmark artefacts.
No external dependencies or LLM requests.
"""

import argparse
import hashlib
import json

from datetime import datetime, timezone
from pathlib import Path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def canonical_digest(data):
    encoded = json.dumps(
        data,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":")
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


parser = argparse.ArgumentParser()

parser.add_argument(
    "--benchmark", required=True, type=Path
)

parser.add_argument(
    "--package", required=True, type=Path
)

parser.add_argument(
    "--output", required=True, type=Path
)

args = parser.parse_args()

benchmark = args.benchmark.resolve()
package = args.package.resolve()

checks = []


def verify(name, actual, expected):

    passed = actual == expected

    checks.append({
        "check": name,
        "actual": actual,
        "expected": expected,
        "status": "PASS" if passed else "FAIL"
    })

    print(f"{'PASS' if passed else 'FAIL'}  {name}")


print("\nINTENT-AI Foundational-01")
print("Historical B001 v3 verification\n")


# --------------------------------------------------
# 1. Original benchmark manifest
# --------------------------------------------------

manifest = load_json(
    benchmark / "provenance/manifest.json"
)

verify(
    "Benchmark identifier",
    manifest["benchmark_id"],
    "B001"
)

verify(
    "Benchmark revision",
    manifest["revision"],
    "v3"
)

verify(
    "Manifest artefact count",
    len(manifest["artifacts"]),
    21
)

verify(
    "Complete benchmark file count",
    sum(p.is_file() for p in benchmark.rglob("*")),
    23
)


# --------------------------------------------------
# 2. Original integrity manifest
# --------------------------------------------------

checksum_file = (
    benchmark / "provenance/checksums.sha256"
)

checksum_entries = []

for line in checksum_file.read_text().splitlines():

    if not line.strip():
        continue

    expected, relative = line.split(maxsplit=1)

    relative = relative.lstrip("*")

    checksum_entries.append(relative)

    path = benchmark / relative

    verify(
        f"Historical integrity: {relative}",
        sha256(path),
        expected
    )

verify(
    "Historical checksum entry count",
    len(checksum_entries),
    22
)

verify(
    "Historical checksum coverage",
    sorted(checksum_entries),
    sorted(
        list(manifest["artifacts"])
        + ["provenance/manifest.json"]
    )
)


# --------------------------------------------------
# 3. Manifest sizes and hashes
# --------------------------------------------------

for relative, metadata in sorted(
    manifest["artifacts"].items()
):

    path = benchmark / relative

    verify(
        f"Manifest hash: {relative}",
        sha256(path),
        metadata["sha256"]
    )

    verify(
        f"Manifest size: {relative}",
        path.stat().st_size,
        metadata["size_bytes"]
    )


# --------------------------------------------------
# 4. Historical ED1 reference
# --------------------------------------------------

ed1 = load_json(
    package
    / "experiments/EP004/analysis"
    / "EP004_ED1_semantic_evaluation_v1.1.0"
    / "EP004_ED1_completed_semantic_register.json"
)

verify(
    "ED1 reference intention identity",
    sha256(
        benchmark / "reference/reference_intentions.json"
    ),
    ed1["reference_catalogue_sha256"]
)


# --------------------------------------------------
# 5. Historical ED2 references
# --------------------------------------------------

ed2 = load_json(
    package
    / "experiments/EP003/analysis"
    / "EP003_reference_catalogues.json"
)

for relative in (
    "reference/reference_gaps.json",
    "reference/reference_consequences.json"
):

    verify(
        f"ED2 reference identity: {relative}",
        sha256(benchmark / relative),
        ed2["catalogues"][relative]["sha256"]
    )

    verify(
        f"ED2 reference content: {relative}",
        load_json(benchmark / relative),
        ed2["catalogues"][relative]["content"]
    )


# --------------------------------------------------
# 6. EP002 to EP003 public continuity
# --------------------------------------------------

ep003_benchmark = (
    package / "experiments/EP003/benchmarks/B001/v3"
)

for filename in (
    "initial_requirements.json",
    "input_domain.json",
    "public_interface.json"
):

    relative = Path("public") / filename

    verify(
        f"EP002-EP003 public identity: {filename}",
        sha256(benchmark / relative),
        sha256(ep003_benchmark / relative)
    )


# --------------------------------------------------
# 7. Historical ED3 provenance
# --------------------------------------------------

ep005_runs = package / "experiments/EP005/runs"

pilot = ep005_runs / "EP005_C001"
campaign = ep005_runs / "EP005_C002"

protocol = load_json(
    campaign / "EP005_protocol.json"
)

for relative, expected in sorted(
    protocol["source_hashes"].items()
):

    verify(
        f"ED3 source identity: {relative}",
        sha256(benchmark / relative),
        expected
    )

private_reference = (
    campaign / "EP005_private_reference.json"
)

verify(
    "ED3 private reference identity",
    sha256(private_reference),
    protocol["reference_catalogue_sha256"]
)

candidate_name = "EP005_candidate_catalogue.json"

candidate_path = campaign / candidate_name

candidate = load_json(candidate_path)

verify(
    "ED3 pilot-main candidate file identity",
    sha256(pilot / candidate_name),
    sha256(candidate_path)
)

verify(
    "ED3 pilot-main candidate JSON equality",
    load_json(pilot / candidate_name),
    candidate
)

verify(
    "ED3 canonical candidate digest",
    canonical_digest(candidate),
    protocol["candidate_catalogue_sha256"]
)

campaign_hashes = {}

for line in (
    campaign / "SHA256SUMS"
).read_text().splitlines():

    if line.strip():

        digest, filename = line.split(maxsplit=1)

        campaign_hashes[
            filename.lstrip("*")
        ] = digest

for filename in (
    candidate_name,
    "EP005_private_reference.json"
):

    verify(
        f"ED3 campaign integrity: {filename}",
        sha256(campaign / filename),
        campaign_hashes[filename]
    )


# --------------------------------------------------
# 8. Historical validation report
# --------------------------------------------------

validation = load_json(
    benchmark / "provenance/validation_report.json"
)

expected_characteristics = {
    "intention_count": 14,
    "total_weight": 58,
    "mandatory_count": 12,
    "decision_count": 10,
    "acceptance_test_count": 36,
    "stakeholder_response_count": 17,
    "consequence_record_count": 22,
    "checks_passed": 25,
    "checks_failed": 0
}

for key, expected in expected_characteristics.items():

    verify(
        f"Historical validation report: {key}",
        validation[key],
        expected
    )


# --------------------------------------------------
# 9. Verification report
# --------------------------------------------------

passed = sum(
    c["status"] == "PASS" for c in checks
)

failed = len(checks) - passed

report = {
    "project": "INTENT-AI",
    "paper": "Foundational-01",
    "benchmark": "B001_v3",
    "verification_version": "1.0.0",
    "verified_at_utc": datetime.now(
        timezone.utc
    ).isoformat(),
    "verification_type":
        "HISTORICAL_BENCHMARK_PROVENANCE",
    "historical_manifest_status":
        manifest["status"],
    "historical_benchmark_frozen":
        manifest["benchmark_frozen"],
    "historical_execution_authorized":
        manifest["empirical_execution_authorized"],
    "historical_validation_status":
        manifest["validation_status"],
    "historical_structural_checks_reexecuted": False,
    "independent_semantic_validation": False,
    "candidate_file_sha256":
        sha256(candidate_path),
    "candidate_canonical_sha256":
        canonical_digest(candidate),
    "checks_total": len(checks),
    "checks_passed": passed,
    "checks_failed": failed,
    "additional_llm_requests": 0,
    "verification_status":
        "PASS" if failed == 0 else "FAIL",
    "checks": checks
}

args.output.parent.mkdir(
    parents=True,
    exist_ok=True
)

with args.output.open("x", encoding="utf-8") as handle:

    json.dump(
        report,
        handle,
        indent=2,
        ensure_ascii=False
    )

    handle.write("\n")

print("\n" + "=" * 60)

print("Verification checks:", len(checks))
print("Passed:", passed)
print("Failed:", failed)

print(
    "Historical benchmark status:",
    manifest["status"]
)

print(
    "Historical benchmark frozen:",
    manifest["benchmark_frozen"]
)

print("Additional LLM requests: 0")

print("Output:", args.output)

print(
    "Verification:",
    "PASS" if failed == 0 else "FAIL"
)

raise SystemExit(0 if failed == 0 else 1)

