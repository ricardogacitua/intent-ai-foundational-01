python3 - <<'PY'
import json
import hashlib
import importlib.util
import sys

from pathlib import Path
from copy import deepcopy

ROOT = Path.home() / "intent-ai-experiments/EP003"

E2E = (
	ROOT / "analysis/offline_execution_validation"
	/ "20261128_222447_204303"
)

ENGINE = (
	ROOT / "evaluation"
	/ "prepare_adjudication_evidence_v1_0_0.py"
)

REPORT = (
	ROOT / "analysis"
	/ "EP003_evidence_preparation_validation_v1.0.0.json"
)

OUTPUT = (
	ROOT / "analysis"
	/ "synthetic_adjudication_evidence_v1.0.0"
)

EXPECTED = {
	E2E / "SHA256SUMS":
		"f877f562012b9bbb1e17da18be547fda40c9819e8a6eaa842292fdd153e61263",

	E2E / "EP003_end_to_end_validation_v1.0.0.json":
		"4bbc97c620059fa92b754530e3605b99f7469257d33b21cae7b09aaefa45b4b8",

	ROOT / "orchestration/detection_engine_v1_0_0.py":
		"7b205978b4bd637bb3c7c592973cdb795055c6782959a70c179f1381a54de9f0",

	ROOT / "experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json":
		"ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616",

	ROOT / "evaluation/compute_detection_metrics_v1_0_0.py":
		"8c73cb1ea975a77d740c20417ba4d8e5e5c624e8e942f3d2410036d58e47474b",

	ROOT / "analysis/EP003_metric_computation_validation_v1.0.0.json":
		"d294b577529961e5c6c2206d46eca84c2e38a80f2524b6d275c1bcb7bf7e154d"
}

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def preserve(path, content):
	if path.exists():
		assert path.read_text(encoding="utf-8") == content, path
		return "EXISTING_RECORD_VERIFIED"

	with path.open("x", encoding="utf-8") as f:
		f.write(content)

	return "NEW_RECORD_CREATED"

def serialise(value):
	return json.dumps(
		value,
		indent=2,
		ensure_ascii=False,
		allow_nan=False,
		sort_keys=True
	)

# 1. Verify upstream artefacts.

for path, checksum in EXPECTED.items():
	assert sha256(path) == checksum, path

manifest = {}

for line in (E2E / "SHA256SUMS").read_text().splitlines():
	checksum, relative = line.split("  ", 1)

	assert relative not in manifest

	path = (E2E / relative).resolve()

	assert path.is_relative_to(E2E.resolve())
	assert sha256(path) == checksum, relative

	manifest[relative] = checksum

assert len(manifest) == 56

# 2. Implement evidence preparation.

source = r'''import json
import hashlib
import importlib.util
import re
import sys

from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]

PINNED_FILES = __PINNED_FILES__

SYNTHETIC_ROOT = ROOT / __SYNTHETIC_ROOT__

VERSION = "1.0.0"


def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_dependencies():
	for relative, expected in PINNED_FILES.items():
		if sha256(ROOT / relative) != expected:
			raise ValueError(
				f"Dependency checksum mismatch: {relative}"
			)


def load_execution_engine():
	path = (
		ROOT / "orchestration"
		/ "detection_engine_v1_0_0.py"
	)

	sys.dont_write_bytecode = True

	spec = importlib.util.spec_from_file_location(
		"ep003_execution_engine",
		path
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module


def load_manifest():
	entries = {}

	for line in (
		SYNTHETIC_ROOT / "SHA256SUMS"
	).read_text().splitlines():

		checksum, relative = line.split("  ", 1)

		if relative in entries:
			raise ValueError("Duplicate manifest entry")

		path = (SYNTHETIC_ROOT / relative).resolve()

		if not path.is_relative_to(
			SYNTHETIC_ROOT.resolve()
		):
			raise ValueError("Invalid manifest path")

		if sha256(path) != checksum:
			raise ValueError(
				f"Manifest checksum mismatch: {relative}"
			)

		entries[relative] = checksum

	if len(entries) != 56:
		raise ValueError("Unexpected manifest size")

	return entries


def prepare_evidence(session_directory, review_id):
	verify_dependencies()

	if not re.fullmatch(r"RV[0-9]{4,}", review_id):
		raise ValueError("Invalid review identifier")

	session_directory = Path(session_directory)

	if session_directory.is_symlink():
		raise ValueError("Symlink session directory")

	session_directory = session_directory.resolve()

	if session_directory.parent != SYNTHETIC_ROOT.resolve():
		raise ValueError("Unauthorised execution directory")

	manifest = load_manifest()

	engine = load_execution_engine()

	engine.verify_implementation()

	public_inputs = engine.load_public_inputs()

	source_hashes = {}

	def read_verified(filename):
		path = session_directory / filename

		relative = str(
			path.relative_to(SYNTHETIC_ROOT)
		)

		if path.is_symlink():
			raise ValueError("Symlink evidence file")

		if relative not in manifest:
			raise ValueError(
				f"Unregistered evidence file: {filename}"
			)

		content = path.read_bytes()

		actual = hashlib.sha256(content).hexdigest()

		if actual != manifest[relative]:
			raise ValueError(
				f"Evidence checksum mismatch: {filename}"
			)

		source_hashes[filename] = actual

		return content.decode("utf-8")

	execution = engine.strict_json(
		read_verified("execution_report.json")
	)

	if execution["status"] != "VALID_OUTPUT":
		raise ValueError(
			"Execution is not a valid detection output"
		)

	if execution["execution_mode"] != "OFFLINE_SYNTHETIC":
		raise ValueError("Non-synthetic execution rejected")

	if execution["experimental_session"] is not False:
		raise ValueError("Empirical execution rejected")

	if execution["external_api_calls"] != 0:
		raise ValueError("Unexpected external API calls")

	if execution["validation_errors"]:
		raise ValueError("Execution validation errors")

	metadata = engine.strict_json(
		read_verified("request_metadata.json")
	)

	detection = engine.strict_json(
		read_verified("detection.json")
	)

	raw_response = read_verified("raw_response.txt")

	read_verified("request.txt")

	session_id = execution["session_id"]
	treatment = execution["treatment"]

	for record in (metadata, detection):
		if record["session_id"] != session_id:
			raise ValueError("Session identity mismatch")

		if record["treatment"] != treatment:
			raise ValueError("Treatment identity mismatch")

	if session_directory.name != session_id:
		raise ValueError("Session directory mismatch")

	if metadata["execution_mode"] != "OFFLINE_SYNTHETIC":
		raise ValueError("Request execution mode mismatch")

	if metadata["public_input_checksums"] != (
		engine.PUBLIC_CHECKSUMS
	):
		raise ValueError("Public input checksum mismatch")

	if source_hashes["request.txt"] != (
		metadata["request_sha256"]
	):
		raise ValueError("Request checksum mismatch")

	if source_hashes["request.txt"] != (
		execution["request_sha256"]
	):
		raise ValueError("Execution request mismatch")

	if source_hashes["raw_response.txt"] != (
		execution["raw_response_sha256"]
	):
		raise ValueError("Raw response checksum mismatch")

	# Revalidate the original raw response.

	validated = engine.parse_and_validate(
		raw_response,
		treatment,
		session_id,
		public_inputs
	)

	if validated["status"] != "VALID_OUTPUT":
		raise ValueError("Raw response revalidation failed")

	output = validated["output"]

	icim = None

	if treatment == "GD0":

		if output != detection:
			raise ValueError("Raw detection mismatch")

		if (session_directory / "icim.json").exists():
			raise ValueError("Unexpected GD0 ICIM artefact")

	elif treatment == "GD1":

		icim = engine.strict_json(
			read_verified("icim.json")
		)

		if output["detection"] != detection:
			raise ValueError("Raw detection mismatch")

		if output["icim"] != icim:
			raise ValueError("Raw ICIM mismatch")

	else:
		raise ValueError("Unknown treatment")

	# Construct a reviewer-facing copy.

	gaps = deepcopy(detection["detected_gaps"])

	delegated = deepcopy(
		detection["delegated_decisions"]
	)

	intention_map = {}

	if icim is not None:
		intention_map = {
			item["id"]: item["description"]
			for item in icim["intentions"]
		}

	transformations = []

	for gap in gaps:

		original = gap["affected_intentions"]

		resolved = []

		for intention in original:

			if (
				treatment == "GD1"
				and re.fullmatch(r"V[0-9]{3,}", intention)
			):

				if intention not in intention_map:
					raise ValueError(
						"Unresolved ICIM intention reference"
					)

				description = intention_map[intention]

				resolved.append(description)

				transformations.append({
					"detected_gap_id": gap[
						"detected_gap_id"
					],
					"field": "affected_intentions",
					"original_value": intention,
					"reviewer_value": description
				})

			else:
				resolved.append(intention)

		gap["affected_intentions"] = resolved

	reviewer = {
		"evidence_version": VERSION,
		"review_id": review_id,
		"evidence_class": "SYNTHETIC_ONLY",
		"masking_description": "PARTIAL_TREATMENT_MASKING",
		"detection_sha256": source_hashes["detection.json"],
		"public_benchmark": public_inputs,
		"detected_gaps": gaps,
		"delegated_decisions": delegated
	}

	# Identify possible residual treatment cues.
	# Do not remove them automatically.

	reviewer_text = json.dumps(
		reviewer,
		ensure_ascii=False,
		allow_nan=False
	)

	residual_cues = sorted(set(
		re.findall(
			r"\b(?:GD0|GD1|ICIM|V[0-9]{3,}|"
			r"K[0-9]{3,}|CD[0-9]{3,})\b",
			reviewer_text
		)
	))

	custodian = {
		"evidence_version": VERSION,
		"review_id": review_id,
		"evidence_class": "SYNTHETIC_ONLY",
		"session_id": session_id,
		"treatment": treatment,
		"source_directory": str(
			session_directory.relative_to(ROOT)
		),
		"source_checksums": source_hashes,
		"public_input_checksums": (
			metadata["public_input_checksums"]
		),
		"detection_ids": [
			gap["detected_gap_id"]
			for gap in detection["detected_gaps"]
		],
		"delegated_ids": [
			decision["local_decision_id"]
			for decision in detection["delegated_decisions"]
		],
		"transformations": transformations,
		"residual_treatment_cues": residual_cues,
		"full_blinding_established": False,
		"reference_catalogue_loaded": False,
		"semantic_adjudication_performed": False,
		"empirical_evaluation_authorised": False
	}

	return {
		"reviewer_evidence": reviewer,
		"custodian_record": custodian
	}
'''

source = source.replace(
	"__PINNED_FILES__",
	repr({
		str(path.relative_to(ROOT)): checksum
		for path, checksum in EXPECTED.items()
	})
)

source = source.replace(
	"__SYNTHETIC_ROOT__",
	repr(str(E2E.relative_to(ROOT)))
)

compile(source, str(ENGINE), "exec")

engine_status = preserve(ENGINE, source)

# 3. Import the preserved implementation.

sys.dont_write_bytecode = True

spec = importlib.util.spec_from_file_location(
	"ep003_evidence_preparation",
	ENGINE
)

engine = importlib.util.module_from_spec(spec)
spec.loader.exec_module(engine)

# 4. Prepare the three valid synthetic sessions.
#
# Review identifiers are deliberately unrelated to
# treatment labels. This is not a blinded campaign.

assignments = {
	"RV0001": "TEST02_VALID_GD1",
	"RV0002": "TEST03_EMPTY_DETECTION",
	"RV0003": "TEST01_VALID_GD0"
}

packages = {
	review_id: engine.prepare_evidence(
		E2E / session,
		review_id
	)
	for review_id, session in assignments.items()
}

tests = []

def check(name, condition):
	assert condition, name

	tests.append({
		"name": name,
		"passed": True
	})

	print("PASS:", name)

def rejected(name, operation, message):
	try:
		operation()
	except ValueError as exc:
		check(name, message in str(exc))
	else:
		raise AssertionError(name)

# 5. Verify evidence preparation.

check(
	"Three valid evidence packages",
	len(packages) == 3
)

expected_detection_hashes = {
	"RV0001":
		"8eae9e93cba7cda02724ef82def99e1bd21121b53b04c722e5c28c28d1670b0b",
	"RV0002":
		"4e4123e8e4c99a4bcc26e72213fe04b13f526655fbb7c3055a9ebe96f105ff94",
	"RV0003":
		"f4df6671e23011b9f43a900cecc78092a1a827161edfc93bdd21b3a20af032e4"
}

for review_id, package in packages.items():

	reviewer = package["reviewer_evidence"]
	custodian = package["custodian_record"]

	session = assignments[review_id]

	original = json.loads(
		(E2E / session / "detection.json").read_text()
	)

	check(
		f"{review_id}: detection checksum bound",
		reviewer["detection_sha256"]
		== expected_detection_hashes[review_id]
		== custodian["source_checksums"]["detection.json"]
	)

	check(
		f"{review_id}: treatment metadata excluded",
		not {
			"session_id",
			"treatment",
			"icim",
			"source_directory",
			"execution_report",
			"raw_response"
		}.intersection(reviewer)
	)

	check(
		f"{review_id}: original identity preserved",
		custodian["session_id"] == session
		and custodian["treatment"] == original["treatment"]
	)

	check(
		f"{review_id}: detection identifiers preserved",
		[
			gap["detected_gap_id"]
			for gap in reviewer["detected_gaps"]
		] == custodian["detection_ids"]
	)

	check(
		f"{review_id}: delegation evidence preserved",
		reviewer["delegated_decisions"]
		== original["delegated_decisions"]
	)

	check(
		f"{review_id}: all detection fields preserved",
		len(reviewer["detected_gaps"])
		== len(original["detected_gaps"])
		and all(
			{
				k: v for k, v in prepared.items()
				if k != "affected_intentions"
			} == {
				k: v for k, v in source_gap.items()
				if k != "affected_intentions"
			}
			for prepared, source_gap in zip(
				reviewer["detected_gaps"],
				original["detected_gaps"]
			)
		)
	)

	reconstructed = deepcopy(
		original["detected_gaps"]
	)

	for transformation in custodian["transformations"]:

		for gap in reconstructed:

			if gap["detected_gap_id"] == (
				transformation["detected_gap_id"]
			):
				gap["affected_intentions"] = [
					transformation["reviewer_value"]
					if value == transformation["original_value"]
					else value
					for value in gap["affected_intentions"]
				]

	check(
		f"{review_id}: transformations traceable",
		reconstructed == reviewer["detected_gaps"]
	)

	check(
		f"{review_id}: masking limitations preserved",
		custodian["full_blinding_established"] is False
		and reviewer["masking_description"]
			== "PARTIAL_TREATMENT_MASKING"
	)

check(
	"Empty detection remains valid",
	packages["RV0002"]["reviewer_evidence"][
		"detected_gaps"
	] == []
)

check(
	"Common public benchmark evidence",
	all(
		package["reviewer_evidence"]["public_benchmark"]
		== packages["RV0001"]["reviewer_evidence"][
			"public_benchmark"
		]
		for package in packages.values()
	)
)

check(
	"GD0 requires no ICIM transformations",
	packages["RV0003"]["custodian_record"][
		"transformations"
	] == []
)

check(
	"GD1 ICIM provenance preserved",
	"icim.json" in packages["RV0001"][
		"custodian_record"
	]["source_checksums"]
)

# 6. Reject invalid execution evidence.

invalid_sessions = sorted(
	path for path in E2E.iterdir()
	if path.is_dir()
	and (path / "execution_report.json").is_file()
	and path.name not in assignments.values()
)

assert len(invalid_sessions) == 10

for path in invalid_sessions:

	rejected(
		f"{path.name}: invalid execution rejected",
		lambda path=path: engine.prepare_evidence(
			path,
			"RV9999"
		),
		"Execution is not a valid detection output"
	)

rejected(
	"Invalid review identifier rejected",
	lambda: engine.prepare_evidence(
		E2E / "TEST01_VALID_GD0",
		"GD0_TEST"
	),
	"Invalid review identifier"
)

rejected(
	"External execution directory rejected",
	lambda: engine.prepare_evidence(
		ROOT,
		"RV9999"
	),
	"Unauthorised execution directory"
)

check(
	"Deterministic evidence preparation",
	all(
		engine.prepare_evidence(
			E2E / session,
			review_id
		) == packages[review_id]
		for review_id, session in assignments.items()
	)
)

check(
	"Strict JSON serialisation",
	bool(serialise(packages))
)

assert len(tests) == 43
assert all(test["passed"] for test in tests)

# 7. Preserve reviewer and custodian artefacts separately.

reviewer_directory = OUTPUT / "reviewer"
custodian_directory = OUTPUT / "custodian"

reviewer_directory.mkdir(parents=True, exist_ok=True)

custodian_directory.mkdir(
	parents=True,
	exist_ok=True,
	mode=0o700
)

inventory = {}

for review_id, package in packages.items():

	for directory, key in [
		(reviewer_directory, "reviewer_evidence"),
		(custodian_directory, "custodian_record")
	]:

		path = directory / f"{review_id}.json"

		preserve(
			path,
			serialise(package[key])
		)

		inventory[str(path.relative_to(OUTPUT))] = (
			sha256(path)
		)

manifest_text = "".join(
	f"{checksum}  {relative}\n"
	for relative, checksum in sorted(inventory.items())
)

manifest_path = OUTPUT / "SHA256SUMS"

preserve(manifest_path, manifest_text)

# 8. Reverify original evidence.

for path, checksum in EXPECTED.items():
	assert sha256(path) == checksum

for relative, checksum in manifest.items():
	assert sha256(E2E / relative) == checksum

for relative, checksum in inventory.items():
	assert sha256(OUTPUT / relative) == checksum

# 9. Preserve validation report.

report = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.9.5.2",
	"version": "1.0.0",
	"status": "STRUCTURAL_VALIDATION_PASSED",
	"engine_sha256": sha256(ENGINE),
	"upstream_checksums": {
		str(path.relative_to(ROOT)): checksum
		for path, checksum in EXPECTED.items()
	},
	"synthetic_review_assignments": assignments,
	"evidence_inventory": inventory,
	"evidence_manifest_sha256": sha256(manifest_path),
	"tests": tests,
	"tests_passed": len(tests),
	"tests_failed": 0,
	"valid_evidence_packages": len(packages),
	"invalid_executions_rejected": len(invalid_sessions),
	"masking_policy": "PARTIAL_TREATMENT_MASKING",
	"full_blinding_established": False,
	"hidden_reference_loaded": False,
	"semantic_validation": False,
	"independent_validation": False,
	"reference_frozen": False,
	"protocol_frozen": False,
	"campaign_authorised": False,
	"external_api_calls": 0,
	"empirical_experimental_sessions": 0,
	"limitations": [
		"Restricted to preserved synthetic executions.",
		"Treatment masking does not establish full blinding.",
		"Residual treatment cues may remain in free text.",
		"Standalone ICIM intention identifiers are resolved.",
		"Embedded ICIM references are not rewritten.",
		"Directory separation does not establish independent access control.",
		"Reference catalogue preparation remains pending.",
		"Approved adjudication checksum binding remains pending.",
		"Empirical review identifier allocation remains pending."
	]
}

report_status = preserve(
	REPORT,
	serialise(report)
)

# 10. Report completion.

print()
print("=" * 60)
print("EP003.9.5.2 — ADJUDICATION EVIDENCE PREPARATION")
print("=" * 60)

print("Upstream checksums: VERIFIED")
print("Original manifest entries verified:", len(manifest))
print("Valid synthetic evidence packages:", len(packages))
print("Invalid executions rejected:", len(invalid_sessions))
print("Raw response revalidation: ENABLED")
print("Detection checksum binding: VERIFIED")
print("Reviewer/custodian separation: IMPLEMENTED")
print("ICIM intention resolution: IMPLEMENTED")
print("Treatment masking: PARTIAL")
print("Full blinding established: False")
print("Synthetic tests passed:", len(tests))
print("Synthetic tests failed: 0")

print()
print("SYNTHETIC EVIDENCE SUMMARY")

for review_id, package in packages.items():

	reviewer = package["reviewer_evidence"]
	custodian = package["custodian_record"]

	print(
		review_id,
		"| Gaps:", len(reviewer["detected_gaps"]),
		"| Transformations:", len(custodian["transformations"]),
		"| Residual cues:", custodian["residual_treatment_cues"]
	)

print()
print("Evidence preparation engine:", ENGINE)
print("Preservation:", engine_status)
print("SHA-256:", sha256(ENGINE))

print()
print("Evidence directory:", OUTPUT)
print("Evidence manifest entries:", len(inventory))
print("Manifest SHA-256:", sha256(manifest_path))

print()
print("Validation report:", REPORT)
print("Preservation:", report_status)
print("SHA-256:", sha256(REPORT))

print()
print("Hidden reference loaded: False")
print("Semantic validation: NOT PERFORMED")
print("Independent validation: False")
print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print("Original EP002 files modified: 0")
print("Existing evidence overwritten: 0")
print("New API calls: 0")
print("Empirical experiments executed: 0")
print("=" * 60)
PY