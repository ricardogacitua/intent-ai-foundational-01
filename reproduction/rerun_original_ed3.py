
#!/usr/bin/env python3

"""
INTENT-AI Foundational-01
Portable original ED3 analysis reproduction.

Version: 1.0.1

Re-executes the unmodified historical ED3 analysis
using archived experimental evidence.

No external Python dependencies.
No additional LLM inference.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

from datetime import datetime, timezone
from pathlib import Path


ANALYSIS = "EP005_ED3_empirical_evaluation_v1.0.0"

SCRIPT = "EP005_ED3_analysis_v1_0_0.py"

FINAL = "EP005_ED3_final_results.json"

FILES = [
    "EP005_ED3_alternative_probabilities.csv",
    SCRIPT,
    "EP005_ED3_decision_metrics.json",
    FINAL,
    "EP005_ED3_observations.csv",
    "EP005_ED3_observations.json",
    "EP005_ED3_stability.json"
]


def sha256(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def verify_manifest(directory):

    entries = {}

    manifest = directory / "SHA256SUMS"

    for line in manifest.read_text().splitlines():

        if not line.strip():
            continue

        expected, relative = line.split(maxsplit=1)

        relative = relative.lstrip("*")

        path = (directory / relative).resolve()

        if not path.is_relative_to(directory.resolve()):
            raise RuntimeError(
                f"Unsafe manifest path: {relative}"
            )

        if relative in entries:
            raise RuntimeError(
                f"Duplicate manifest entry: {relative}"
            )

        actual = sha256(path)

        if actual != expected:
            raise RuntimeError(
                f"Checksum mismatch: {path}"
            )

        entries[relative] = actual

    if not entries:
        raise RuntimeError("Empty integrity manifest")

    return entries


def snapshot(directory):

    return {
        str(path.relative_to(directory)): sha256(path)
        for path in sorted(directory.rglob("*"))
        if path.is_file()
    }


def compare_json(a, b, path="$"):

    differences = []

    if type(a) is not type(b):

        return [{
            "path": path,
            "original": a,
            "regenerated": b
        }]

    if isinstance(a, dict):

        for key in sorted(set(a) | set(b)):

            child = f"{path}.{key}"

            if key not in a or key not in b:

                differences.append({
                    "path": child,
                    "original_present": key in a,
                    "regenerated_present": key in b,
                    "original": a.get(key),
                    "regenerated": b.get(key)
                })

            else:

                differences.extend(
                    compare_json(a[key], b[key], child)
                )

    elif isinstance(a, list):

        if len(a) != len(b):

            differences.append({
                "path": path + ".length",
                "original": len(a),
                "regenerated": len(b)
            })

        for index, (x, y) in enumerate(zip(a, b)):

            differences.extend(
                compare_json(x, y, f"{path}[{index}]")
            )

    elif a != b:

        differences.append({
            "path": path,
            "original": a,
            "regenerated": b
        })

    return differences


def valid_timestamp(value):

    if not isinstance(value, str):
        return False

    try:
        parsed = datetime.fromisoformat(value)
        return parsed.tzinfo is not None

    except ValueError:
        return False




def valid_campaign_manifest_transition(difference, package):

    if difference.get("path") != (
        "$.source_campaign_manifest_sha256"
    ):
        return False

    provenance_path = (
        package / "docs/ED3_PUBLICATION_PROVENANCE.json"
    )

    if not provenance_path.is_file():
        return False

    provenance = load_json(provenance_path)

    expected_historical = (
        "357946d03c8a0d9a21c0352ef355143990"
        "1f242709cd9554690a8c47b4a6541d"
    )

    expected_publication = (
        "eee2bf6535859fda4fe7b3b575249605633"
        "e5c5816bc4bd4e90a9e79d4ffec2c"
    )

    manifest = (
        package
        / "experiments/EP005/runs/EP005_C002/SHA256SUMS"
    )

    return (
        provenance.get("historical_sha256")
        == expected_historical

        and provenance.get("publication_sha256")
        == expected_publication

        and difference.get("original")
        == expected_historical

        and difference.get("regenerated")
        == expected_publication

        and sha256(manifest)
        == expected_publication
    )


parser = argparse.ArgumentParser()

parser.add_argument(
    "--package", required=True, type=Path
)

parser.add_argument(
    "--benchmark", required=True, type=Path
)

parser.add_argument(
    "--output", required=True, type=Path
)

args = parser.parse_args()

package = args.package.resolve()
benchmark = args.benchmark.resolve()
output = args.output.resolve()

if output.is_relative_to(package):
    raise RuntimeError(
        "Output must be outside the source package"
    )

if output.is_relative_to(benchmark):
    raise RuntimeError(
        "Output must be outside the source benchmark"
    )

output.mkdir(parents=True, exist_ok=False)

original = (
    package / "experiments/EP005/analysis" / ANALYSIS
)

campaign = (
    package / "experiments/EP005/runs/EP005_C002"
)

print("\nINTENT-AI Foundational-01")
print("Original ED3 analysis reproduction\n")


# 1. Verify historical inputs

original_manifest = verify_manifest(original)
campaign_manifest = verify_manifest(campaign)

if set(original_manifest) != set(FILES):
    raise RuntimeError(
        "Unexpected original analysis manifest"
    )

before = {
    "analysis": snapshot(original),
    "campaign": snapshot(campaign),
    "benchmark": snapshot(benchmark)
}

print(
    "Original analysis files verified:",
    len(original_manifest)
)

print(
    "Original campaign files verified:",
    len(campaign_manifest)
)


# 2. Isolated execution

with tempfile.TemporaryDirectory(
    prefix="intent_ai_ed3_"
) as temporary:

    home = Path(temporary)

    root = home / "intent-ai-experiments"

    benchmark_copy = (
        root / "EP002/benchmarks/B001/v3"
    )

    campaign_copy = (
        root / "EP005/runs/EP005_C002"
    )

    shutil.copytree(benchmark, benchmark_copy)
    shutil.copytree(campaign, campaign_copy)

    environment = os.environ.copy()
    environment["HOME"] = str(home)

    # Avoid exposing common provider credentials.

    for key in list(environment):

        if (
            "API_KEY" in key.upper()
            or "ACCESS_TOKEN" in key.upper()
        ):
            environment.pop(key)

    process = subprocess.run(
        [sys.executable, str(original / SCRIPT)],
        cwd=home,
        env=environment,
        capture_output=True,
        text=True
    )

    (output / "ED3_reexecution.log").write_text(
        process.stdout + "\n" + process.stderr,
        encoding="utf-8"
    )

    if process.returncode != 0:

        raise RuntimeError(
            "Original analysis failed. "
            "Inspect ED3_reexecution.log"
        )

    regenerated = (
        root / "EP005/analysis" / ANALYSIS
    )

    regenerated_manifest = verify_manifest(
        regenerated
    )

    if set(regenerated_manifest) != set(FILES):

        raise RuntimeError(
            "Unexpected regenerated analysis manifest"
        )

    shutil.copytree(
        regenerated,
        output / "regenerated"
    )


# 3. Verify source preservation

after = {
    "analysis": snapshot(original),
    "campaign": snapshot(campaign),
    "benchmark": snapshot(benchmark)
}

source_unchanged = before == after


# 4. Compare scientific artefacts

regenerated = output / "regenerated"

comparisons = []

for filename in FILES:

    original_path = original / filename
    regenerated_path = regenerated / filename

    byte_identical = (
        sha256(original_path)
        == sha256(regenerated_path)
    )

    result = {
        "file": filename,
        "byte_identical": byte_identical,
        "original_sha256": sha256(original_path),
        "regenerated_sha256": sha256(regenerated_path)
    }

    if filename == FINAL:

        a = load_json(original_path)
        b = load_json(regenerated_path)

        differences = compare_json(a, b)

        permitted = []
        unexpected = []

        for difference in differences:

            if (
                difference["path"] == "$.created_at"
                and valid_timestamp(
                    difference.get("original")
                )
                and valid_timestamp(
                    difference.get("regenerated")
                )
            ):

                permitted.append(difference)

            elif valid_campaign_manifest_transition(
                difference, package
            ):

                permitted.append(difference)

            else:

                unexpected.append(difference)

        result["permitted_metadata_differences"] = (
            permitted
        )

        result["unexpected_differences"] = (
            unexpected
        )

        result["status"] = (
            "PASS" if not unexpected else "FAIL"
        )

    else:

        result["status"] = (
            "PASS" if byte_identical else "FAIL"
        )

    comparisons.append(result)

    print(result["status"], filename)


# 5. Consolidated verification report

passed = sum(
    item["status"] == "PASS"
    for item in comparisons
)

byte_identical = sum(
    item["byte_identical"]
    for item in comparisons
)

success = (
    passed == len(FILES)
    and source_unchanged
)

report = {
    "project": "INTENT-AI",
    "paper": "Foundational-01",
    "evaluation_dimension": "ED3",
    "verification_version": "1.0.1",
    "verified_at_utc": datetime.now(
        timezone.utc
    ).isoformat(),
    "verification_type":
        "ORIGINAL_ANALYSIS_REEXECUTION",
    "historical_campaign_files_verified":
        len(campaign_manifest),
    "original_analysis_files_verified":
        len(original_manifest),
    "regenerated_analysis_files_verified":
        len(regenerated_manifest),
    "scientific_artefacts_compared": len(FILES),
    "scientific_artefacts_passed": passed,
    "byte_identical_artefacts": byte_identical,
    "source_artefacts_unchanged": source_unchanged,
    "permitted_metadata_fields": [
        "$.created_at",
        "$.source_campaign_manifest_sha256"
    ],
    "fresh_llm_inference_requested": False,
    "independent_experimental_replication": False,
    "verification_status":
        "PASS" if success else "FAIL",
    "comparisons": comparisons
}

report_path = (
    output / "ED3_original_reexecution_report.json"
)

with report_path.open("x", encoding="utf-8") as handle:

    json.dump(report, handle, indent=2)
    handle.write("\n")


# 6. Preserve generated outputs

generated_files = sorted(
    path for path in output.rglob("*")
    if path.is_file()
)

with (output / "SHA256SUMS").open("x") as handle:

    for path in generated_files:

        handle.write(
            f"{sha256(path)}  "
            f"{path.relative_to(output)}\n"
        )


print("\n" + "=" * 60)

print("Campaign files verified:", len(campaign_manifest))
print("Scientific artefacts:", len(FILES))
print("Scientific artefacts passed:", passed)
print("Byte-identical artefacts:", byte_identical)
print("Original evidence unchanged:", source_unchanged)
print("Output:", output)
print("Verification:", "PASS" if success else "FAIL")

raise SystemExit(0 if success else 1)
