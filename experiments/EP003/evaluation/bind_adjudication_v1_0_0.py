import json
import hashlib
import importlib.util
import re
import sys

from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]

PINNED_FILES = {'experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json': 'ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616', 'experimental_protocol/EP003_semantic_reference_approval_v1.0.0.json': '94dc3231f40584df07992467ac913b4da29d31c6dac92df0661a7d9be29c0f6d', 'evaluation/EP003_adjudication_schema_v1.0.0.json': '6bb9846b80e2b8a3945786c0d6a41ccbf7f405c48767afab7d57926d433136e1', 'evaluation/validate_adjudication_v1_0_0.py': '5ee861cf53b37547f56ccb7b3eb2bab514c8ac2f01a3d8613de89a65ee825caa', 'evaluation/reference_projection_v1_0_0.py': 'f2d68626cea63c8c2730e38d1647d2fa1486bf04b317bd48ecd68e530f2b62d3', 'evaluation/compute_detection_metrics_v1_0_0.py': '8c73cb1ea975a77d740c20417ba4d8e5e5c624e8e942f3d2410036d58e47474b', 'evaluation/prepare_adjudication_evidence_v1_0_0.py': 'e5b099d21ca5ff45ee1cc8436b239af13505c93bbf33ffda7d0e54ee8dd15281', 'analysis/EP003_evidence_preparation_validation_v1.0.0.json': '7a1657858f7fe3fbe0aff5685dcf9ba00028dd212e404993948d68e5d3697584', 'analysis/synthetic_adjudication_evidence_v1.0.0/SHA256SUMS': '2d086cf440be9abd571e4b557de9a5fede00bfc599253156d46d984dc09e5fd0', 'analysis/EP003_reference_projection_validation_v1.0.0.json': '7fd52ae5cfc0f6d2cf14a15a14727275b32ac71b24856a01788966e7a8572db0', 'analysis/EP003_metric_computation_validation_v1.0.0.json': 'd294b577529961e5c6c2206d46eca84c2e38a80f2524b6d275c1bcb7bf7e154d', 'benchmarks/B001/v3/reference/EP003_semantic_adjudication_v0.2.0.json': '5ebc1ea4e72a3573dea9a1d871768b0a1c6cfa0991812ca535b54b80a1edeb58', 'benchmarks/B001/v3/reference/EP003_gap_detection_reference_v0.1.0.json': '383d22127e9feccdbf8e13099737387959a4d881881c6ee8bc17316cb97ed03b'}

EVIDENCE = (
	ROOT / "analysis"
	/ "synthetic_adjudication_evidence_v1.0.0"
)

VERSION = "1.0.0"

REFERENCE_PATHS = [
	"benchmarks/B001/v3/reference/EP003_semantic_adjudication_v0.2.0.json",
	"benchmarks/B001/v3/reference/EP003_gap_detection_reference_v0.1.0.json",
	"experimental_protocol/EP003_semantic_reference_approval_v1.0.0.json"
]


def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()


def object_sha256(value):
	content = json.dumps(
		value,
		ensure_ascii=False,
		sort_keys=True,
		separators=(",", ":"),
		allow_nan=False
	).encode("utf-8")

	return hashlib.sha256(content).hexdigest()


def verify_dependencies():
	for relative, expected in PINNED_FILES.items():
		if sha256(ROOT / relative) != expected:
			raise ValueError(
				f"Dependency checksum mismatch: {relative}"
			)


def load_module(name, relative):
	sys.dont_write_bytecode = True

	spec = importlib.util.spec_from_file_location(
		name,
		ROOT / relative
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module


def load_verified_evidence(review_id):
	verify_dependencies()

	if not re.fullmatch(r"RV[0-9]{4,}", review_id):
		raise ValueError("Invalid review identifier")

	manifest = {}

	for line in (
		EVIDENCE / "SHA256SUMS"
	).read_text().splitlines():

		checksum, relative = line.split("  ", 1)

		if relative in manifest:
			raise ValueError("Duplicate manifest entry")

		path = EVIDENCE / relative

		if (
			path.is_symlink()
			or not path.resolve().is_relative_to(
				EVIDENCE.resolve()
			)
		):
			raise ValueError("Invalid evidence path")

		if sha256(path) != checksum:
			raise ValueError("Evidence checksum mismatch")

		manifest[relative] = checksum

	if len(manifest) != 6:
		raise ValueError("Unexpected evidence manifest size")

	reviewer_relative = f"reviewer/{review_id}.json"
	custodian_relative = f"custodian/{review_id}.json"

	if (
		reviewer_relative not in manifest
		or custodian_relative not in manifest
	):
		raise ValueError("Unknown review identifier")

	reviewer = json.loads(
		(EVIDENCE / reviewer_relative).read_text()
	)

	custodian = json.loads(
		(EVIDENCE / custodian_relative).read_text()
	)

	if (
		reviewer["review_id"] != review_id
		or custodian["review_id"] != review_id
	):
		raise ValueError("Review identity mismatch")

	if (
		reviewer["evidence_class"] != "SYNTHETIC_ONLY"
		or custodian["evidence_class"] != "SYNTHETIC_ONLY"
	):
		raise ValueError("Non-synthetic evidence rejected")

	if custodian["empirical_evaluation_authorised"]:
		raise ValueError("Unexpected empirical authorisation")

	preparation = load_module(
		"ep003_preparation",
		"evaluation/prepare_adjudication_evidence_v1_0_0.py"
	)

	source_directory = ROOT / custodian["source_directory"]

	reconstructed = preparation.prepare_evidence(
		source_directory,
		review_id
	)

	if reconstructed["reviewer_evidence"] != reviewer:
		raise ValueError("Reviewer reconstruction mismatch")

	if reconstructed["custodian_record"] != custodian:
		raise ValueError("Custodian reconstruction mismatch")

	detection_path = source_directory / "detection.json"

	detection_sha256 = sha256(detection_path)

	if not (
		detection_sha256
		== reviewer["detection_sha256"]
		== custodian["source_checksums"]["detection.json"]
	):
		raise ValueError("Detection evidence checksum mismatch")

	return {
		"reviewer": reviewer,
		"custodian": custodian,
		"reviewer_sha256": manifest[reviewer_relative],
		"custodian_sha256": manifest[custodian_relative],
		"detection_sha256": detection_sha256
	}


def bind_adjudication(
	review_id,
	adjudication,
	reviewed_evidence_sha256,
	allow_synthetic=False
):
	if allow_synthetic is not True:
		raise ValueError("Synthetic evaluation not enabled")

	evidence = load_verified_evidence(review_id)

	reviewer = evidence["reviewer"]
	custodian = evidence["custodian"]

	if reviewed_evidence_sha256 != evidence["reviewer_sha256"]:
		raise ValueError("Reviewed evidence checksum mismatch")

	if adjudication["review_status"] != "DRAFT":
		raise ValueError(
			"Approved adjudications are not enabled"
		)

	if adjudication["adjudicator_id"] != "SYNTHETIC_TEST":
		raise ValueError("Non-synthetic adjudicator rejected")

	if adjudication["session_id"] != custodian["session_id"]:
		raise ValueError("Adjudication session mismatch")

	if (
		adjudication["detection_sha256"]
		!= evidence["detection_sha256"]
	):
		raise ValueError("Adjudication detection checksum mismatch")

	if adjudication["masking_status"] != "PARTIALLY_MASKED":
		raise ValueError("Masking status mismatch")

	validator = load_module(
		"ep003_adjudication_validator",
		"evaluation/validate_adjudication_v1_0_0.py"
	)

	errors = validator.validate_adjudication(
		adjudication,
		expected_detection_ids=custodian["detection_ids"],
		expected_delegated_ids=custodian["delegated_ids"]
	)

	if errors:
		raise ValueError(
			"Invalid adjudication: " + "; ".join(errors)
		)

	assessed_delegations = {
		record["local_decision_id"]
		for record in adjudication["delegation_recognition"]
	}

	if assessed_delegations != set(custodian["delegated_ids"]):
		raise ValueError("Incomplete delegation assessment")

	binding = {
		"binding_version": VERSION,
		"review_id": review_id,
		"session_id": custodian["session_id"],
		"treatment": custodian["treatment"],
		"evidence_class": "SYNTHETIC_ONLY",
		"review_status": "DRAFT",
		"reviewer_sha256": evidence["reviewer_sha256"],
		"custodian_sha256": evidence["custodian_sha256"],
		"detection_sha256": evidence["detection_sha256"],
		"adjudication_object_sha256": object_sha256(
			adjudication
		),
		"reference_checksums": {
			relative: PINNED_FILES[relative]
			for relative in REFERENCE_PATHS
		},
		"protocol_sha256": PINNED_FILES[
			"experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json"
		],
		"detection_ids": custodian["detection_ids"],
		"delegated_ids": custodian["delegated_ids"],
		"semantic_validation": False,
		"independent_validation": False,
		"researcher_approval_established": False,
		"reference_frozen": False,
		"protocol_frozen": False,
		"campaign_authorised": False
	}

	return {
		"binding": binding,
		"adjudication": deepcopy(adjudication)
	}


def verify_binding(package, allow_synthetic=False):
	if allow_synthetic is not True:
		raise ValueError("Synthetic evaluation not enabled")

	if set(package) != {"binding", "adjudication"}:
		raise ValueError("Unexpected binding package structure")

	binding = package["binding"]
	adjudication = package["adjudication"]

	if (
		object_sha256(adjudication)
		!= binding["adjudication_object_sha256"]
	):
		raise ValueError("Adjudication content checksum mismatch")

	reconstructed = bind_adjudication(
		binding["review_id"],
		adjudication,
		binding["reviewer_sha256"],
		allow_synthetic=True
	)

	if reconstructed != package:
		raise ValueError("Binding reconstruction mismatch")

	return True


def evaluate_bound_adjudication(
	package,
	allow_synthetic=False
):
	verify_binding(
		package,
		allow_synthetic=allow_synthetic
	)

	binding = package["binding"]

	projection = load_module(
		"ep003_projection",
		"evaluation/reference_projection_v1_0_0.py"
	)

	metrics = load_module(
		"ep003_metrics",
		"evaluation/compute_detection_metrics_v1_0_0.py"
	)

	projections = projection.project_all(
		package["adjudication"],
		binding["detection_ids"],
		binding["delegated_ids"],
		allow_draft=True
	)

	results = metrics.compute_all_configurations(
		projections,
		allow_draft=True
	)

	return {
		"evaluation_version": VERSION,
		"evidence_class": "SYNTHETIC_ONLY",
		"binding_object_sha256": object_sha256(binding),
		"adjudication_object_sha256": binding[
			"adjudication_object_sha256"
		],
		"detection_sha256": binding["detection_sha256"],
		"reviewer_sha256": binding["reviewer_sha256"],
		"reference_checksums": binding["reference_checksums"],
		"projections": projections,
		"metric_results": results,
		"semantic_validation": False,
		"independent_validation": False,
		"empirical_evaluation": False
	}
