python3 - <<'PY'
import json
import hashlib
import importlib.util
import sys
import platform

from pathlib import Path
from copy import deepcopy
from datetime import datetime, timezone
from importlib.metadata import version

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"

ENGINE = (
	EP003 / "orchestration"
	/ "detection_engine_v1_0_0.py"
)

ENGINE_REPORT = (
	EP003 / "analysis"
	/ "EP003_detection_engine_validation_v1.0.0.json"
)

ICIM_REPORT = (
	EP003 / "analysis"
	/ "EP003_icim_schema_validation_v1.0.0.json"
)

EXPECTED = {
	ENGINE:
		"7b205978b4bd637bb3c7c592973cdb795055c6782959a70c179f1381a54de9f0",
	ENGINE_REPORT:
		"ab05094275d0eb33d141ded77dd68617778b940d811204e146a12ed962b03235",
	ICIM_REPORT:
		"f1ef3ce97ed9e6bc12eb7ca30810613e7c5392959ddd8cb505f0d4e7a2904e94"
}

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

def write_json(path, content):
	with path.open("x", encoding="utf-8") as f:
		json.dump(
			content,
			f,
			indent=2,
			ensure_ascii=False,
			allow_nan=False
		)

# 1. Verify upstream implementation artefacts.

for path, checksum in EXPECTED.items():
	assert sha256(path) == checksum, path.name

engine_report = load(ENGINE_REPORT)

assert engine_report["tests_passed"] == 14
assert engine_report["live_provider_enabled"] is False
assert engine_report["campaign_authorised"] is False

# 2. Import the preserved execution engine.

sys.dont_write_bytecode = True

spec = importlib.util.spec_from_file_location(
	"ep003_detection_engine", ENGINE
)

engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)

engine.verify_implementation()

public = engine.load_public_inputs()

assert len(public) == 3

# 3. Create an isolated validation directory.
#
# Validation outputs are deliberately kept outside
# the empirical campaign directory.

stamp = datetime.now(timezone.utc).strftime(
	"%Y%m%d_%H%M%S_%f"
)

ROOT = (
	EP003 / "analysis"
	/ "offline_execution_validation"
	/ stamp
)

ROOT.mkdir(parents=True, exist_ok=False)

REPORT = (
	ROOT
	/ "EP003_end_to_end_validation_v1.0.0.json"
)

tests = []
provider_invocations = 0

# 4. Construct artificial detection fixtures.
#
# These records test structural behaviour only.
# They are not scientific gap annotations.

evidence_pointer = "/requirements/0"

engine.resolve_pointer(
	public["initial_requirements.json"],
	evidence_pointer
)

synthetic_evidence = {
	"source_file": "initial_requirements.json",
	"location": evidence_pointer,
	"observation": (
		"Artificial observation for structural testing."
	)
}

synthetic_gap = {
	"detected_gap_id": "DG001",
	"gap_type": "omission",
	"description": "Artificial unresolved issue.",
	"affected_intentions": [
		"Artificial intention."
	],
	"associated_decision": "Artificial decision.",
	"alternative_interpretations": [
		"Artificial alternative one.",
		"Artificial alternative two."
	],
	"public_evidence": [
		deepcopy(synthetic_evidence)
	],
	"potential_consequences": [
		"Artificial behavioural consequence."
	],
	"authority_assessment": "undetermined",
	"clarification_required": "yes",
	"clarification_question": (
		"Which artificial alternative is intended?"
	)
}

def detection_fixture(
	session_id,
	treatment="GD0",
	empty=False
):
	return {
		"schema_version": "1.0.0",
		"session_id": session_id,
		"treatment": treatment,
		"detected_gaps": (
			[] if empty
			else [deepcopy(synthetic_gap)]
		),
		"delegated_decisions": []
	}

def combined_fixture(session_id):
	icim = deepcopy(
		load(ICIM_REPORT)["synthetic_fixture"]
	)

	icim["session_id"] = session_id

	detection = detection_fixture(
		session_id,
		treatment="GD1"
	)

	detection["detected_gaps"][0][
		"affected_intentions"
	] = ["V002"]

	return {
		"icim": icim,
		"detection": detection
	}

# 5. Define a reusable end-to-end test procedure.

def run_test(
	name,
	treatment,
	raw_response,
	expected_status,
	expected_error=None
):
	global provider_invocations

	directory = ROOT / name

	provider = engine.SyntheticProvider(
		raw_response
	)

	result = engine.execute_offline(
		treatment=treatment,
		session_id=name,
		provider=provider,
		output_directory=directory
	)

	provider_invocations += provider.invocations

	assert provider.invocations == 1, name

	assert result["status"] == expected_status, (
		name, result
	)

	assert result["external_api_calls"] == 0

	assert result["experimental_session"] is False

	assert (
		directory / "request.txt"
	).is_file()

	assert (
		directory / "request_metadata.json"
	).is_file()

	assert (
		directory / "raw_response.txt"
	).is_file()

	assert (
		directory / "execution_report.json"
	).is_file()

	assert (
		directory / "raw_response.txt"
	).read_text(encoding="utf-8") == raw_response

	assert result["raw_response_sha256"] == sha256(
		directory / "raw_response.txt"
	)

	assert result["request_sha256"] == sha256(
		directory / "request.txt"
	)

	if expected_error is not None:
		assert any(
			expected_error in error
			for error in result["validation_errors"]
		), (name, result["validation_errors"])

	if expected_status == "VALID_OUTPUT":

		assert (
			directory / "detection.json"
		).is_file()

		assert (
			directory / "icim.json"
		).is_file() == (treatment == "GD1")

		parsed = engine.strict_json(raw_response)

		expected_detection = (
			parsed["detection"]
			if treatment == "GD1"
			else parsed
		)

		assert load(
			directory / "detection.json"
		) == expected_detection

		if treatment == "GD1":
			assert load(
				directory / "icim.json"
			) == parsed["icim"]

	else:

		assert not (
			directory / "detection.json"
		).exists()

		assert not (
			directory / "icim.json"
		).exists()

	tests.append({
		"name": name,
		"treatment": treatment,
		"expected_status": expected_status,
		"actual_status": result["status"],
		"passed": True,
		"validation_errors": result["validation_errors"],
		"artefact_directory": name
	})

	print(f"PASS: {name}")

# 6. Execute positive validation tests.

name = "TEST01_VALID_GD0"

run_test(
	name,
	"GD0",
	json.dumps(detection_fixture(name)),
	"VALID_OUTPUT"
)

name = "TEST02_VALID_GD1"

run_test(
	name,
	"GD1",
	json.dumps(combined_fixture(name)),
	"VALID_OUTPUT"
)

name = "TEST03_EMPTY_DETECTION"

run_test(
	name,
	"GD0",
	json.dumps(
		detection_fixture(name, empty=True)
	),
	"VALID_OUTPUT"
)

# 7. Execute negative validation tests.

run_test(
	"TEST04_MALFORMED_JSON",
	"GD0",
	"This is not JSON.",
	"INVALID_JSON"
)

run_test(
	"TEST05_DUPLICATE_JSON_PROPERTIES",
	"GD0",
	'{"example":1,"example":2}',
	"INVALID_JSON",
	"Duplicate JSON property"
)

name = "TEST06_INVALID_SCHEMA"

bad = detection_fixture(name)
bad["detected_gaps"][0]["gap_type"] = "invalid"

run_test(
	name,
	"GD0",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"SCHEMA:"
)

name = "TEST07_DUPLICATE_DETECTION_ID"

bad = detection_fixture(name)

duplicate = deepcopy(
	bad["detected_gaps"][0]
)

duplicate["description"] = (
	"Different description with duplicate ID."
)

bad["detected_gaps"].append(duplicate)

run_test(
	name,
	"GD0",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"DUPLICATE_IDENTIFIER"
)

name = "TEST08_INVALID_EVIDENCE_POINTER"

bad = detection_fixture(name)

bad["detected_gaps"][0]["public_evidence"][0][
	"location"
] = "/__nonexistent_test_field__"

run_test(
	name,
	"GD0",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"INVALID_EVIDENCE_LOCATION"
)

name = "TEST09_DANGLING_ICIM_RELATIONSHIP"

bad = combined_fixture(name)

bad["icim"]["relationships"][0][
	"target_id"
] = "V999"

run_test(
	name,
	"GD1",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"UNKNOWN_RELATIONSHIP_ENDPOINT"
)

name = "TEST10_UNKNOWN_ICIM_INTENTION"

bad = combined_fixture(name)

bad["detection"]["detected_gaps"][0][
	"affected_intentions"
] = ["V999"]

run_test(
	name,
	"GD1",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"UNKNOWN_ICIM_INTENTION"
)

name = "TEST11_SESSION_MISMATCH"

bad = detection_fixture("DIFFERENT_SESSION")

run_test(
	name,
	"GD0",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"DETECTION_SESSION_IDENTIFIER_MISMATCH"
)

name = "TEST12_TREATMENT_MISMATCH"

bad = detection_fixture(
	name,
	treatment="GD1"
)

run_test(
	name,
	"GD0",
	json.dumps(bad),
	"INVALID_OUTPUT",
	"TREATMENT_MISMATCH"
)

# 8. Simulate provider failure without network access.

name = "TEST13_PROVIDER_FAILURE"

provider = engine.SyntheticProvider("")

def fail_invoke(prompt):
	provider.invocations += 1
	raise RuntimeError(
		"Artificial provider failure."
	)

provider.invoke = fail_invoke

directory = ROOT / name

result = engine.execute_offline(
	treatment="GD0",
	session_id=name,
	provider=provider,
	output_directory=directory
)

provider_invocations += provider.invocations

assert provider.invocations == 1
assert result["status"] == "PROVIDER_ERROR"
assert result["external_api_calls"] == 0

assert (
	directory / "request.txt"
).is_file()

assert (
	directory / "execution_report.json"
).is_file()

assert not (
	directory / "detection.json"
).exists()

assert not (
	directory / "icim.json"
).exists()

assert not (
	directory / "raw_response.txt"
).exists()

tests.append({
	"name": name,
	"expected_status": "PROVIDER_ERROR",
	"actual_status": result["status"],
	"passed": True,
	"artefact_directory": name
})

print(f"PASS: {name}")

# 9. Verify overwrite protection.

name = "TEST14_OVERWRITE_PROTECTION"

existing = ROOT / "TEST01_VALID_GD0"

before = {
	str(p.relative_to(existing)): sha256(p)
	for p in existing.rglob("*")
	if p.is_file()
}

provider = engine.SyntheticProvider("{}")

try:
	engine.execute_offline(
		treatment="GD0",
		session_id=name,
		provider=provider,
		output_directory=existing
	)

except FileExistsError:
	rejected = True

else:
	rejected = False

assert rejected
assert provider.invocations == 0

after = {
	str(p.relative_to(existing)): sha256(p)
	for p in existing.rglob("*")
	if p.is_file()
}

assert before == after

tests.append({
	"name": name,
	"expected_status": "OVERWRITE_REJECTED",
	"actual_status": "OVERWRITE_REJECTED",
	"passed": True
})

print(f"PASS: {name}")

# 10. Verify unauthorised provider rejection.

name = "TEST15_UNAUTHORISED_PROVIDER"

class UnauthorisedProvider:
	def __init__(self):
		self.invocations = 0

	def invoke(self, prompt):
		self.invocations += 1
		raise RuntimeError(
			"This method must never execute."
		)

provider = UnauthorisedProvider()

try:
	engine.execute_offline(
		treatment="GD0",
		session_id=name,
		provider=provider,
		output_directory=ROOT / name
	)

except PermissionError:
	rejected = True

else:
	rejected = False

assert rejected
assert provider.invocations == 0
assert not (ROOT / name).exists()

tests.append({
	"name": name,
	"expected_status": "PROVIDER_REJECTED",
	"actual_status": "PROVIDER_REJECTED",
	"passed": True
})

print(f"PASS: {name}")

# 11. Verify final test accounting.

assert len(tests) == 15
assert all(test["passed"] for test in tests)
assert provider_invocations == 13

# Recheck preserved upstream implementation.

engine.verify_implementation()
engine.load_public_inputs()

for path, checksum in EXPECTED.items():
	assert sha256(path) == checksum

# 12. Inventory all generated validation artefacts.

inventory = [
	{
		"path": str(path.relative_to(ROOT)),
		"sha256": sha256(path),
		"size_bytes": path.stat().st_size
	}
	for path in sorted(ROOT.rglob("*"))
	if path.is_file()
]

# 13. Preserve the final validation report.

report = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.8.7",
	"validation_version": "1.0.0",
	"created_utc": datetime.now(
		timezone.utc
	).isoformat(),
	"status": "END_TO_END_VALIDATION_PASSED",
	"execution_mode": "OFFLINE_SYNTHETIC",
	"engine_sha256": sha256(ENGINE),
	"upstream_checksums": {
		str(path.relative_to(EP003)): checksum
		for path, checksum in EXPECTED.items()
	},
	"environment": {
		"python_version": platform.python_version(),
		"platform": platform.platform(),
		"jsonschema_version": version("jsonschema")
	},
	"tests": tests,
	"tests_passed": len(tests),
	"tests_failed": 0,
	"synthetic_provider_invocations": (
		provider_invocations
	),
	"valid_synthetic_outputs": 3,
	"invalid_synthetic_outputs": 9,
	"simulated_provider_failures": 1,
	"protected_operations": 2,
	"artefact_inventory": inventory,
	"hidden_reference_loaded": False,
	"semantic_validation": False,
	"live_provider_enabled": False,
	"reference_frozen": False,
	"protocol_frozen": False,
	"campaign_authorised": False,
	"external_api_calls": 0,
	"empirical_experimental_sessions": 0,
	"limitations": [
		"Artificial responses do not measure AI performance.",
		"Provider failure is simulated.",
		"Public evidence relevance is not established.",
		"Logical reference isolation is not an OS sandbox.",
		"Live provider integration remains pending.",
		"Full numerical parser hardening remains pending.",
		"Semantic matching and evaluation metrics remain pending."
	]
}

write_json(REPORT, report)

# 14. Preserve a checksum manifest.

manifest = ROOT / "SHA256SUMS"

files = [
	path
	for path in sorted(ROOT.rglob("*"))
	if path.is_file()
]

with manifest.open("x", encoding="utf-8") as f:
	for path in files:
		f.write(
			f"{sha256(path)}  "
			f"{path.relative_to(ROOT)}\n"
		)

# 15. Verify the complete manifest.

verified = 0

for line in manifest.read_text().splitlines():
	checksum, relative = line.split("  ", 1)

	assert sha256(ROOT / relative) == checksum

	verified += 1

assert verified == len(files)

# 16. Report completion.

print()
print("=" * 60)
print("EP003.8.7 — END-TO-END STRUCTURAL VALIDATION")
print("=" * 60)

print("Upstream checksums: VERIFIED")
print("Public input checksums: VERIFIED")
print("GD0 end-to-end execution: PASSED")
print("GD1 end-to-end execution: PASSED")
print("Tests passed:", len(tests))
print("Tests failed: 0")
print()

print("Valid synthetic outputs: 3")
print("Invalid synthetic outputs: 9")
print("Simulated provider failures: 1")
print("Protected operations: 2")
print("Synthetic provider invocations:", provider_invocations)
print()

print("Raw response preservation: VERIFIED")
print("Validated output preservation: VERIFIED")
print("Failure diagnostics: VERIFIED")
print("Overwrite protection: VERIFIED")
print("Unauthorised provider rejection: VERIFIED")
print("Upstream artefact preservation: VERIFIED")
print("Manifest entries verified:", verified)
print()

print("Validation directory:", ROOT)
print("Validation report:", REPORT)
print("Report SHA-256:", sha256(REPORT))
print("Manifest SHA-256:", sha256(manifest))
print()

print("Hidden reference loaded: False")
print("Semantic validation: NOT PERFORMED")
print("Live provider enabled: False")
print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print("Original EP002 files modified: 0")
print("Existing evidence overwritten: 0")
print("New API calls: 0")
print("Empirical experiments executed: 0")
print("=" * 60)
PY