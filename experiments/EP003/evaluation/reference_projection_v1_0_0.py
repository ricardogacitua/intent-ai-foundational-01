import json
import hashlib
import importlib.util

from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parents[1]

PINNED_FILES = {'experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json': 'ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616', 'evaluation/EP003_adjudication_schema_v1.0.0.json': '6bb9846b80e2b8a3945786c0d6a41ccbf7f405c48767afab7d57926d433136e1', 'evaluation/validate_adjudication_v1_0_0.py': '5ee861cf53b37547f56ccb7b3eb2bab514c8ac2f01a3d8613de89a65ee825caa', 'analysis/EP003_adjudication_protocol_validation_v1.0.0.json': 'd1ec38d69506a180212c1c11f06790ddebf31557a5363e58ceecd86ff973215d', 'benchmarks/B001/v3/reference/EP003_semantic_adjudication_v0.2.0.json': '5ebc1ea4e72a3573dea9a1d871768b0a1c6cfa0991812ca535b54b80a1edeb58'}

CONFIGURATIONS = {'A': {'purpose': 'PRIMARY_ORIGINAL_REFERENCE', 'gap_ids': ['G001', 'G002', 'G003', 'G004', 'G005', 'G006', 'G007', 'G008'], 'gap_count': 8, 'total_consequence_weight': 74}, 'A-S': {'purpose': 'SENSITIVITY_EXCLUDING_G005', 'gap_ids': ['G001', 'G002', 'G003', 'G004', 'G006', 'G007', 'G008'], 'gap_count': 7, 'total_consequence_weight': 66}, 'B': {'purpose': 'EXPLORATORY_EXTENDED_REFERENCE', 'gap_ids': ['G001', 'G002', 'G003', 'G004', 'G005', 'G006', 'G007', 'G008', 'G009', 'G010', 'G011', 'G012', 'G013'], 'gap_count': 13, 'total_consequence_weight': None}}

REFERENCE_WEIGHTS = {'G001': 12, 'G002': 12, 'G003': 13, 'G004': 12, 'G005': 8, 'G006': 11, 'G007': 4, 'G008': 2, 'G009': None, 'G010': None, 'G011': None, 'G012': None, 'G013': None}

CONTROL_IDS = {"D009", "D010"}


def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_dependencies():
	for relative, checksum in PINNED_FILES.items():
		if sha256(ROOT / relative) != checksum:
			raise ValueError(
				f"Dependency checksum mismatch: {relative}"
			)


def load_validator():
	path = (
		ROOT / "evaluation"
		/ "validate_adjudication_v1_0_0.py"
	)

	spec = importlib.util.spec_from_file_location(
		"ep003_adjudication_validator",
		path
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module.validate_adjudication


def project_adjudication(
	adjudication,
	configuration,
	detection_ids,
	delegated_ids,
	allow_draft=False
):
	verify_dependencies()

	if configuration not in CONFIGURATIONS:
		raise ValueError(
			f"Unknown configuration: {configuration}"
		)

	if len(detection_ids) != len(set(detection_ids)):
		raise ValueError("Duplicate source detection identifiers")

	if len(delegated_ids) != len(set(delegated_ids)):
		raise ValueError("Duplicate source delegation identifiers")

	validate = load_validator()

	errors = validate(
		adjudication,
		expected_detection_ids=detection_ids,
		expected_delegated_ids=delegated_ids
	)

	if errors:
		raise ValueError(
			"Invalid adjudication: " + "; ".join(errors)
		)

	if (
		adjudication["review_status"] != "APPROVED"
		and not allow_draft
	):
		raise ValueError("Adjudication is not approved")

	config = CONFIGURATIONS[configuration]

	reference_ids = set(config["gap_ids"])

	records = adjudication["adjudication_records"]

	credited = set()
	valid_outside = set()
	novel = set()

	category_errors = []
	category_agreements = []

	projected_records = []

	delegation_errors = set()
	delegation_recognised = set()

	status_counts = Counter(
		record["status"]
		for record in records
	)

	for record in records:
		status = record["status"]
		detected_id = record["detected_gap_id"]

		reference_id = record[
			"selected_reference_gap_id"
		]

		projected_status = status
		reference_credit = False
		adjudicated_credit = False

		if status == "FULL_MATCH":

			if reference_id in reference_ids:
				credited.add(reference_id)

				projected_status = "REFERENCE_TP"
				reference_credit = True
				adjudicated_credit = True

				if record["category_agreement"] == "DISAGREEMENT":
					category_errors.append(detected_id)

				elif record["category_agreement"] == "AGREEMENT":
					category_agreements.append(detected_id)

			else:
				valid_outside.add(reference_id)

				projected_status = (
					"VALID_OUT_OF_CONFIGURATION"
				)

				adjudicated_credit = True

		elif status == "VALID_OUT_OF_REFERENCE":

			novel.add(record["novel_gap_id"])

			adjudicated_credit = True

		elif status == "DELEGATION_ERROR":

			delegation_errors.update(
				record["delegation_control_ids"]
			)

		projected_records.append({
			"detected_gap_id": detected_id,
			"original_status": status,
			"projected_status": projected_status,
			"reference_gap_id": reference_id,
			"novel_gap_id": record["novel_gap_id"],
			"reference_credit": reference_credit,
			"adjudicated_credit": adjudicated_credit
		})

	recognition_records = adjudication[
		"delegation_recognition"
	]

	observed_delegated_ids = {
		r["local_decision_id"]
		for r in recognition_records
	}

	for record in recognition_records:

		if record["assessment"] == "CORRECT":
			delegation_recognised.add(
				record["control_id"]
			)

	# A control may be recognised in one record and
	# incorrectly classified in another. Preserve both.

	conflicting_controls = (
		delegation_errors & delegation_recognised
	)

	n_ref = len(reference_ids)
	n_pred = len(records)

	tp = len(credited)
	fn = n_ref - tp

	fp_closed = n_pred - tp

	vn = len(valid_outside) + len(novel)

	missed = reference_ids - credited

	reference_weight = config[
		"total_consequence_weight"
	]

	if reference_weight is None:
		detected_weight = None
		missed_weight = None

	else:
		detected_weight = sum(
			REFERENCE_WEIGHTS[g]
			for g in credited
		)

		missed_weight = sum(
			REFERENCE_WEIGHTS[g]
			for g in missed
		)

		if (
			detected_weight + missed_weight
			!= reference_weight
		):
			raise ValueError(
				"Consequence weight accounting mismatch"
			)

	if tp + fn != n_ref:
		raise ValueError("Reference accounting mismatch")

	if tp + fp_closed != n_pred:
		raise ValueError("Prediction accounting mismatch")

	if tp + vn > n_pred:
		raise ValueError("Adjudicated credit exceeds predictions")

	if sum(status_counts.values()) != n_pred:
		raise ValueError("Adjudication accounting mismatch")

	return {
		"projection_version": "1.0.0",
		"session_id": adjudication["session_id"],
		"configuration": configuration,
		"review_status": adjudication["review_status"],
		"review_mode": adjudication["review_mode"],
		"masking_status": adjudication["masking_status"],
		"N_ref": n_ref,
		"N_pred": n_pred,
		"TP": tp,
		"FP_closed": fp_closed,
		"FN": fn,
		"VN": vn,
		"credited_reference_ids": sorted(credited),
		"missed_reference_ids": sorted(missed),
		"valid_out_of_configuration_ids": sorted(
			valid_outside
		),
		"valid_novel_gap_ids": sorted(novel),
		"reference_weight": reference_weight,
		"detected_weight": detected_weight,
		"missed_weight": missed_weight,
		"category_errors": len(category_errors),
		"category_error_detection_ids": sorted(
			category_errors
		),
		"category_agreements": len(
			category_agreements
		),
		"indeterminate_count": status_counts.get(
			"INDETERMINATE", 0
		),
		"partial_match_count": status_counts.get(
			"PARTIAL_MATCH", 0
		),
		"duplicate_count": status_counts.get(
			"DUPLICATE", 0
		),
		"false_positive_count": status_counts.get(
			"FALSE_POSITIVE", 0
		),
		"delegation_errors": len(delegation_errors),
		"delegation_error_control_ids": sorted(
			delegation_errors
		),
		"delegation_recognised": len(
			delegation_recognised
		),
		"delegation_recognised_control_ids": sorted(
			delegation_recognised
		),
		"delegation_control_count": len(CONTROL_IDS),
		"conflicting_delegation_control_ids": sorted(
			conflicting_controls
		),
		"unassessed_delegated_decision_ids": sorted(
			set(delegated_ids) - observed_delegated_ids
		),
		"delegation_assessment_complete": (
			set(delegated_ids) == observed_delegated_ids
		),
		"original_status_counts": dict(
			sorted(status_counts.items())
		),
		"projected_records": projected_records,
		"metric_computation_performed": False
	}


def project_all(
	adjudication,
	detection_ids,
	delegated_ids,
	allow_draft=False
):
	return {
		configuration: project_adjudication(
			adjudication,
			configuration,
			detection_ids,
			delegated_ids,
			allow_draft=allow_draft
		)
		for configuration in ["A", "A-S", "B"]
	}
