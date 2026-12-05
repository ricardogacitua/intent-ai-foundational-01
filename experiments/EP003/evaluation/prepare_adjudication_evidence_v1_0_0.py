import json
import hashlib
import importlib.util
import re
import sys

from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]

PINNED_FILES = {'analysis/offline_execution_validation/20261128_222447_204303/SHA256SUMS': 'f877f562012b9bbb1e17da18be547fda40c9819e8a6eaa842292fdd153e61263', 'analysis/offline_execution_validation/20261128_222447_204303/EP003_end_to_end_validation_v1.0.0.json': '4bbc97c620059fa92b754530e3605b99f7469257d33b21cae7b09aaefa45b4b8', 'orchestration/detection_engine_v1_0_0.py': '7b205978b4bd637bb3c7c592973cdb795055c6782959a70c179f1381a54de9f0', 'experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json': 'ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616', 'evaluation/compute_detection_metrics_v1_0_0.py': '8c73cb1ea975a77d740c20417ba4d8e5e5c624e8e942f3d2410036d58e47474b', 'analysis/EP003_metric_computation_validation_v1.0.0.json': 'd294b577529961e5c6c2206d46eca84c2e38a80f2524b6d275c1bcb7bf7e154d'}

SYNTHETIC_ROOT = ROOT / 'analysis/offline_execution_validation/20261128_222447_204303'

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
