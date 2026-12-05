#!/usr/bin/env python3

"""INTENT-AI Foundational-01 offline reproduction workflow."""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys

from datetime import datetime, timezone
from pathlib import Path


VERSION = "0.1.0"

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "reproduction"


def now():
    return datetime.now(timezone.utc).isoformat()


def sha256(path):
    digest = hashlib.sha256()

    with path.open("rb") as handle:
        for block in iter(
            lambda: handle.read(1024 * 1024), b""
        ):
            digest.update(block)

    return digest.hexdigest()


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def write_json(path, data):
    with path.open("x", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
        handle.write("\n")


def find_unique(root, filename):
    matches = sorted(root.rglob(filename))

    if len(matches) != 1:
        raise RuntimeError(
            f"Expected one {filename}; "
            f"found {len(matches)}"
        )

    return matches[0]


def verify_manifest(manifest, base):

    base = base.resolve()
    count = 0

    for line in manifest.read_text().splitlines():

        if not line.strip():
            continue

        expected, name = line.split(maxsplit=1)
        name = name.lstrip("*")

        path = (base / name).resolve()

        if not path.is_relative_to(base):
            raise RuntimeError(
                f"Unsafe manifest path: {name}"
            )

        if not path.is_file():
            raise RuntimeError(
                f"Missing integrity artefact: {name}"
            )

        if sha256(path) != expected:
            raise RuntimeError(
                f"Checksum mismatch: {name}"
            )

        count += 1

    if count == 0:
        raise RuntimeError("Empty integrity manifest")

    return count


def snapshot(root):

    return {
        str(path.relative_to(root)): sha256(path)
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def clean_environment():

    env = dict(os.environ)

    for key in list(env):

        upper = key.upper()

        if (
            upper.endswith("API_KEY")
            or upper.endswith("ACCESS_TOKEN")
            or upper.endswith("SECRET_KEY")
        ):
            env.pop(key)

    env["PYTHONDONTWRITEBYTECODE"] = "1"

    return env


def run_stage(
    name,
    script,
    arguments,
    logs,
    stages,
    allowed_codes=(0,)
):

    print()
    print("=" * 60)
    print("STAGE:", name)
    print("=" * 60, flush=True)

    command = [
        sys.executable,
        str(SCRIPTS / script)
    ] + [str(value) for value in arguments]

    log = logs / f"{name}.log"

    started = now()

    with log.open("x", encoding="utf-8") as handle:

        process = subprocess.Popen(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            env=clean_environment(),
            cwd=ROOT
        )

        for line in process.stdout:
            print(line, end="", flush=True)
            handle.write(line)

        code = process.wait()

    record = {
        "stage": name,
        "script": script,
        "script_sha256": sha256(SCRIPTS / script),
        "started_at": started,
        "completed_at": now(),
        "exit_code": code,
        "log": str(log.name),
        "log_sha256": sha256(log),
        "execution_status": (
            "COMPLETED"
            if code in allowed_codes
            else "FAILED"
        )
    }

    stages.append(record)

    if code not in allowed_codes:
        raise RuntimeError(
            f"Stage {name} failed: exit code {code}"
        )

    return code


def report_entry(path, root, omit_checks=False):

    data = load_json(path)

    if omit_checks:
        data.pop("checks", None)

    return {
        "filename": path.name,
        "relative_path": str(path.relative_to(root)),
        "sha256": sha256(path),
        "content": data
    }


def write_output_manifest(output):

    manifest = output / "SHA256SUMS"

    files = sorted(
        path for path in output.rglob("*")
        if path.is_file() and path != manifest
    )

    with manifest.open("x", encoding="utf-8") as handle:

        for path in files:

            handle.write(
                f"{sha256(path)}  "
                f"{path.relative_to(output)}\n"
            )

    return verify_manifest(manifest, output)


def main():

    parser = argparse.ArgumentParser(
        description=(
            "Run the complete Foundational-01 "
            "computational reproduction workflow."
        )
    )

    parser.add_argument(
        "--package",
        type=Path,
        default=ROOT
    )

    parser.add_argument(
        "--benchmark",
        type=Path,
        default=None
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True
    )

    args = parser.parse_args()

    package = args.package.resolve()

    benchmark = (
        args.benchmark.resolve()
        if args.benchmark
        else package / "benchmark" / "B001" / "v3"
    )

    output = args.output.resolve()

    if not package.is_dir():
        raise RuntimeError("Package directory missing")

    if not benchmark.is_dir():
        raise RuntimeError("Benchmark directory missing")

    if output.is_relative_to(package):
        raise RuntimeError(
            "Output must be outside the source package"
        )

    if output.is_relative_to(benchmark):
        raise RuntimeError(
            "Output must be outside the benchmark"
        )

    if sys.version_info < (3, 9):
        raise RuntimeError("Python 3.9 or later required")

    output.mkdir(parents=True, exist_ok=False)

    logs = output / "logs"
    results = output / "results"

    logs.mkdir()
    results.mkdir()

    stages = []

    summary = {
        "project": "INTENT-AI",
        "paper": "Foundational-01",
        "workflow_version": VERSION,
        "started_at": now(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "stages": stages,
        "workflow_status": "FAILED",
        "independent_semantic_validation": False,
        "independent_experimental_replication": False
    }

    exit_code = 1

    try:

        # Verify the reproduction components.

        manifest = ROOT / (
            "REPRODUCTION_COMPONENTS_SHA256SUMS"
        )

        summary["component_integrity_checks"] = (
            verify_manifest(manifest, ROOT)
        )

        # Verify the original package manifest if present.

        package_manifest = (
            package / "integrity" / "SHA256SUMS"
        )

        if package_manifest.is_file():

            summary["package_integrity_checks"] = (
                verify_manifest(
                    package_manifest,
                    package
                )
            )

        else:

            summary["package_integrity_checks"] = None

        # Snapshot the scientific source evidence.

        evidence = package / "experiments"

        if not evidence.is_dir():
            raise RuntimeError(
                "Experimental evidence missing"
            )

        evidence_before = snapshot(evidence)
        benchmark_before = snapshot(benchmark)

        summary["source_experimental_files"] = (
            len(evidence_before)
        )

        summary["source_benchmark_files"] = (
            len(benchmark_before)
        )

        register = find_unique(
            evidence / "EP004",
            "EP004_ED1_completed_semantic_register.json"
        )

        files = {
            "B001":
                results / "B001_verified.json",

            "ED1_principal":
                results / "ED1_reproduced_results.json",

            "ED1_supplementary":
                results / "ED1_supplementary.json",

            "ED2_principal":
                results / "ED2_reproduced_results.json",

            "ED2_supplementary":
                results / "ED2_supplementary.json",

            "ED3_principal":
                results / "ED3_reproduced_results.json"
        }

        # Stage 1: historical benchmark.

        run_stage(
            "01_B001",
            "verify_benchmark.py",
            [
                "--benchmark", benchmark,
                "--package", package,
                "--output", files["B001"]
            ],
            logs, stages
        )

        # Stage 2: ED1.

        run_stage(
            "02_ED1_principal",
            "reproduce_ed1.py",
            [
                "--register", register,
                "--output", files["ED1_principal"]
            ],
            logs, stages
        )

        run_stage(
            "03_ED1_supplementary",
            "verify_ed1_supplementary.py",
            [
                "--package", package,
                "--output",
                files["ED1_supplementary"]
            ],
            logs, stages
        )

        # Stage 3: ED2.

        run_stage(
            "04_ED2_principal",
            "reproduce_ed2.py",
            [
                "--package", package,
                "--output", files["ED2_principal"]
            ],
            logs, stages
        )

        run_stage(
            "05_ED2_supplementary",
            "verify_ed2_supplementary.py",
            [
                "--package", package,
                "--output",
                files["ED2_supplementary"]
            ],
            logs, stages
        )

        # Stage 4: ED3.

        run_stage(
            "06_ED3_principal",
            "reproduce_ed3.py",
            [
                "--package", package,
                "--output", files["ED3_principal"]
            ],
            logs, stages
        )

        original_ed3 = (
            results / "ED3_original_reexecution"
        )

        run_stage(
            "07_ED3_original_reexecution",
            "rerun_original_ed3.py",
            [
                "--package", package,
                "--benchmark", benchmark,
                "--output", original_ed3
            ],
            logs, stages
        )

        # Stage 5: generate fresh integration evidence.

        integration = {
            "project": "INTENT-AI",
            "paper": "Foundational-01",
            "generated_at": now(),
            "generation_mode":
                "FRESH_COMPUTATIONAL_REPRODUCTION",
            "reports": {},
            "missing_files": [],
            "ED3_portable_reexecution_reports": [],
            "ED3_regenerated_results": []
        }

        for label, path in files.items():

            entry = report_entry(
                path, output, omit_checks=True
            )

            if (
                entry["content"].get(
                    "verification_status"
                ) != "PASS"
            ):
                raise RuntimeError(
                    f"Verification did not pass: {label}"
                )

            integration["reports"][label] = entry

        wrapper = find_unique(
            original_ed3,
            "ED3_original_reexecution_report.json"
        )

        regenerated = find_unique(
            original_ed3,
            "EP005_ED3_final_results.json"
        )

        integration[
            "ED3_portable_reexecution_reports"
        ].append(
            report_entry(wrapper, output)
        )

        integration[
            "ED3_regenerated_results"
        ].append(
            report_entry(regenerated, output)
        )

        integration_path = (
            output /
            "FOUNDATIONAL_01_INTEGRATION_INPUTS.json"
        )

        write_json(integration_path, integration)

        # Stage 6: manuscript correspondence.

        manuscript_path = (
            results / "Manuscript_verification.json"
        )

        run_stage(
            "08_manuscript_verification",
            "verify_published_results.py",
            [
                "--integration", integration_path,
                "--claims",
                SCRIPTS / "manuscript_claims.json",
                "--output", manuscript_path
            ],
            logs, stages,
            allowed_codes=(0, 2)
        )

        manuscript = load_json(manuscript_path)

        summary["manuscript"] = {
            key: manuscript[key]
            for key in (
                "registered_claims",
                "claims_passed",
                "claims_failed",
                "claims_not_verified",
                "pending_audit_items",
                "verification_status"
            )
        }

        # Verify that historical scientific evidence
        # was not modified.

        summary["experimental_evidence_unchanged"] = (
            evidence_before == snapshot(evidence)
        )

        summary["historical_benchmark_unchanged"] = (
            benchmark_before == snapshot(benchmark)
        )

        if not all([
            summary["experimental_evidence_unchanged"],
            summary["historical_benchmark_unchanged"]
        ]):
            raise RuntimeError(
                "Historical scientific evidence changed"
            )

        if manuscript["claims_failed"] != 0:
            raise RuntimeError(
                "Manuscript numerical discrepancies"
            )

        if manuscript["claims_not_verified"] != 0:
            raise RuntimeError(
                "Unresolved registered numerical claims"
            )

        if (
            manuscript["claims_passed"]
            != manuscript["registered_claims"]
        ):
            raise RuntimeError(
                "Incomplete numerical correspondence"
            )

        summary["workflow_status"] = (
            "PASS_WITH_QUALIFICATIONS"
            if manuscript["pending_audit_items"]
            else "PASS"
        )

        summary["fresh_llm_inference_requested"] = False

        exit_code = 0

    except Exception as error:

        summary["error"] = str(error)

        print()
        print("WORKFLOW ERROR:", error)

    finally:

        summary["completed_at"] = now()

        write_json(
            output / "REPRODUCTION_SUMMARY.json",
            summary
        )

        verified_files = write_output_manifest(output)

        print()
        print("=" * 60)
        print("FOUNDATIONAL-01 REPRODUCTION SUMMARY")
        print("=" * 60)

        print("Executed stages:", len(stages))

        print(
            "Workflow status:",
            summary["workflow_status"]
        )

        if "manuscript" in summary:

            print(
                "Manuscript claims passed:",
                summary["manuscript"]["claims_passed"]
            )

            print(
                "Manuscript claims failed:",
                summary["manuscript"]["claims_failed"]
            )

            print(
                "Pending audit items:",
                len(summary["manuscript"][
                    "pending_audit_items"
                ])
            )

        print("Output integrity checks:", verified_files)
        print("Output:", output)

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
