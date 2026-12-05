python3 - <<'PY'
import json
import hashlib

from pathlib import Path

ROOT = Path.home() / "intent-ai-experiments/EP003"

E2E = (
	ROOT / "analysis/offline_execution_validation"
	/ "20261128_222447_204303"
)

REPORT = (
	E2E / "EP003_end_to_end_validation_v1.0.0.json"
)

MANIFEST = E2E / "SHA256SUMS"

ENGINE = (
	ROOT / "orchestration"
	/ "detection_engine_v1_0_0.py"
)

METRIC_ENGINE = (
	ROOT / "evaluation"
	/ "compute_detection_metrics_v1_0_0.py"
)

METRIC_REPORT = (
	ROOT / "analysis"
	/ "EP003_metric_computation_validation_v1.0.0.json"
)

EXPECTED = {
	REPORT:
		"4bbc97c620059fa92b754530e3605b99f7469257d33b21cae7b09aaefa45b4b8",
	MANIFEST:
		"f877f562012b9bbb1e17da18be547fda40c9819e8a6eaa842292fdd153e61263",
	ENGINE:
		"7b205978b4bd637bb3c7c592973cdb795055c6782959a70c179f1381a54de9f0",
	METRIC_ENGINE:
		"8c73cb1ea975a77d740c20417ba4d8e5e5c624e8e942f3d2410036d58e47474b",
	METRIC_REPORT:
		"d294b577529961e5c6c2206d46eca84c2e38a80f2524b6d275c1bcb7bf7e154d"
}

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

# 1. Verify upstream evidence.

for path, expected in EXPECTED.items():
	assert path.is_file(), path
	assert sha256(path) == expected, path

metric_report = load(METRIC_REPORT)

assert metric_report["tests_passed"] == 62
assert metric_report["tests_failed"] == 0

verified = 0

for line in MANIFEST.read_text().splitlines():
	checksum, relative = line.split("  ", 1)
	path = (E2E / relative).resolve()

	assert path.is_relative_to(E2E.resolve())
	assert sha256(path) == checksum, relative

	verified += 1

assert verified == 56

print("=" * 60)
print("EP003.9.5.1 — EXECUTION ARTEFACT INSPECTION")
print("=" * 60)

print("Upstream checksums: VERIFIED")
print("Manifest entries verified:", verified)
print("Metric validation tests:", metric_report["tests_passed"])

# 2. Inventory preserved execution artefacts.

files = sorted(
	path for path in E2E.rglob("*")
	if path.is_file()
)

print()
print("PRESERVED FILE INVENTORY")
print("-" * 60)

for path in files:
	print(
		str(path.relative_to(E2E)),
		"|",
		path.stat().st_size,
		"bytes"
	)

# 3. Identify JSON artefact structures.

print()
print("JSON ARTEFACT STRUCTURES")
print("-" * 60)

json_count = 0
direct_outputs = []
combined_outputs = []
unparsed_json = []

def is_detection(value):
	return (
		isinstance(value, dict)
		and {
			"schema_version",
			"session_id",
			"treatment",
			"detected_gaps",
			"delegated_decisions"
		}.issubset(value)
	)

def describe_detection(detection):
	return {
		"session_id": detection["session_id"],
		"treatment": detection["treatment"],
		"schema_version": detection["schema_version"],
		"detected_gap_count": len(
			detection["detected_gaps"]
		),
		"delegated_decision_count": len(
			detection["delegated_decisions"]
		),
		"detection_ids": [
			r.get("detected_gap_id")
			for r in detection["detected_gaps"]
		],
		"delegated_ids": [
			r.get("local_decision_id")
			for r in detection["delegated_decisions"]
		]
	}

for path in files:

	if path.suffix.lower() != ".json":
		continue

	json_count += 1

	relative = str(path.relative_to(E2E))

	try:
		data = load(path)
	except (ValueError, UnicodeError) as exc:
		unparsed_json.append(relative)
		print(relative, "| UNPARSEABLE JSON")
		continue

	print()
	print("File:", relative)

	if not isinstance(data, dict):
		print("Root type:", type(data).__name__)
		continue

	print("Root keys:", ", ".join(sorted(data)))

	if is_detection(data):

		entry = {
			"path": relative,
			"sha256": sha256(path),
			**describe_detection(data)
		}

		direct_outputs.append(entry)

		print("Structure: DIRECT DETECTION")
		print(json.dumps(entry, indent=2))

	elif is_detection(data.get("detection")):

		entry = {
			"path": relative,
			"sha256": sha256(path),
			**describe_detection(data["detection"]),
			"icim_present": "icim" in data
		}

		combined_outputs.append(entry)

		print("Structure: COMBINED OUTPUT")
		print(json.dumps(entry, indent=2))

	else:

		for key in [
			"status",
			"session_id",
			"treatment",
			"validation_status",
			"execution_status"
		]:
			if key in data:
				print(f"{key}: {data[key]}")

# 4. Inspect execution engine interfaces.

print()
print("EXECUTION ENGINE INTERFACES")
print("-" * 60)

import ast

tree = ast.parse(
	ENGINE.read_text(encoding="utf-8")
)

for node in tree.body:

	if isinstance(
		node,
		(ast.FunctionDef, ast.AsyncFunctionDef)
	):
		print(
			f"Function: {node.name}"
			f"({ast.unparse(node.args)})"
		)

	elif isinstance(node, ast.ClassDef):
		print("Class:", node.name)

		for method in node.body:
			if isinstance(
				method,
				(ast.FunctionDef, ast.AsyncFunctionDef)
			):
				print(
					f"  Method: {method.name}"
					f"({ast.unparse(method.args)})"
				)

# 5. Inspect preserved artefact filenames in source.

print()
print("JSON FILENAME CONSTANTS")
print("-" * 60)

constants = sorted({
	node.value
	for node in ast.walk(tree)
	if isinstance(node, ast.Constant)
	and isinstance(node.value, str)
	and node.value.endswith(".json")
	and "\n" not in node.value
	and len(node.value) < 250
})

for value in constants:
	print(value)

# 6. Verify that upstream evidence remains unchanged.

for path, expected in EXPECTED.items():
	assert sha256(path) == expected

# 7. Summarise inspection.

print()
print("=" * 60)
print("EP003.9.5.1 — INSPECTION SUMMARY")
print("=" * 60)

print("Preserved files:", len(files))
print("JSON files inspected:", json_count)
print("Direct detection candidates:", len(direct_outputs))
print("Combined output candidates:", len(combined_outputs))
print("Unparseable JSON files:", len(unparsed_json))

print()
print("DIRECT DETECTION CANDIDATES")

for item in direct_outputs:
	print(json.dumps(item, ensure_ascii=False))

print()
print("COMBINED OUTPUT CANDIDATES")

for item in combined_outputs:
	print(json.dumps(item, ensure_ascii=False))

print()
print("Upstream artefact preservation: VERIFIED")
print("Hidden reference loaded: False")
print("Semantic validation: NOT PERFORMED")
print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print("New files created: 0")
print("Existing evidence overwritten: 0")
print("Original EP002 files modified: 0")
print("New API calls: 0")
print("Empirical experiments executed: 0")
print("=" * 60)
PY