
import json
import hashlib
import importlib.util
import sys

from pathlib import Path
from copy import deepcopy

ROOT = Path(__file__).resolve().parents[1]

INTEGRATED = (
	ROOT / "evaluation"
	/ "EP003_integrated_evaluation_v1_1_0.py"
)

RUNNER = (
	ROOT / "orchestration"
	/ "EP003_campaign_runner_v1_2_0.py"
)

def require(condition, message):
	if not condition:
		raise ValueError(message)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def object_sha256(value):
	return hashlib.sha256(
		json.dumps(
			value,
			sort_keys=True,
			separators=(",", ":"),
			ensure_ascii=False,
			allow_nan=False
		).encode("utf-8")
	).hexdigest()

def load_module(name, path):
	sys.dont_write_bytecode = True

	spec = importlib.util.spec_from_file_location(name, path)
	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module

def load_evidence(session_id):
	runner = load_module("ep003_runner", RUNNER)
	legacy = runner.load_legacy()

	provenance = runner.verify_authorisation(legacy)
	plan = legacy.load_json(runner.PLAN)

	matches = [
		s for s in plan["schedule"]
		if s["session_id"] == session_id
	]

	require(len(matches) == 1, "Unknown empirical session")

	session = matches[0]

	directory = ROOT / "runs" / plan["campaign_id"] / session_id

	report = runner.verify_session(
		directory, session, provenance
	)

	require(
		report["status"] == "VALID_OUTPUT"
		and report["empirical_session"] is True
		and report["execution_mode"] == "LIVE_EMPIRICAL",
		"Session is not empirically evaluable"
	)

	engine = legacy.load_detection_engine()
	engine.verify_implementation()

	public = engine.load_public_inputs()

	raw = (directory / "raw_response.txt").read_text()

	parsed = engine.parse_and_validate(
		raw, session["treatment"], session_id, public
	)

	if isinstance(parsed, tuple):
		status, output, errors = parsed
	else:
		status = parsed["status"]
		output = parsed.get("output")
		errors = parsed.get("errors", [])

	require(
		status == "VALID_OUTPUT" and not errors,
		"Original model output failed revalidation"
	)

	detection = legacy.load_json(directory / "detection.json")

	if session["treatment"] == "GD1":
		require(
			output["detection"] == detection
			and output["icim"] ==
			legacy.load_json(directory / "icim.json"),
			"Saved output differs from original response"
		)
	else:
		require(
			output == detection,
			"Saved detection differs from original response"
		)

	require(
		report["detection_sha256"] ==
		sha256(directory / "detection.json"),
		"Detection checksum mismatch"
	)

	return {
		"session_id": session_id,
		"treatment": session["treatment"],
		"detection": detection,
		"detection_sha256": sha256(directory / "detection.json"),
		"execution_report_sha256":
			sha256(directory / "execution_report.json"),
		"session_manifest_sha256":
			sha256(directory / "SHA256SUMS"),
		**provenance
	}

def evaluate_approved(
	session_id,
	adjudication,
	delegation_assessments,
	conflict_reviews,
	approval
):
	evidence = load_evidence(session_id)

	require(
		adjudication["session_id"] == session_id,
		"Adjudication session mismatch"
	)

	require(
		adjudication["detection_sha256"] ==
		evidence["detection_sha256"],
		"Adjudication detection checksum mismatch"
	)

	require(
		adjudication["review_status"] == "APPROVED",
		"Researcher-approved adjudication required"
	)

	require(
		adjudication["adjudicator_id"] != "SYNTHETIC_TEST",
		"Synthetic adjudicator not permitted"
	)

	require(
		approval["decision"] == "APPROVED"
		and approval["reviewer_role"] == "PRINCIPAL_RESEARCHER"
		and bool(approval["reviewer_id"].strip())
		and bool(approval["approval_statement"].strip()),
		"Explicit researcher approval required"
	)

	binding = {
		"session_id": session_id,
		"detection_sha256": evidence["detection_sha256"],
		"execution_report_sha256":
			evidence["execution_report_sha256"],
		"session_manifest_sha256":
			evidence["session_manifest_sha256"],
		"freeze_sha256": evidence["freeze_sha256"],
		"adjudication_sha256": object_sha256(adjudication),
		"delegation_sha256": object_sha256(delegation_assessments),
		"conflict_reviews_sha256": object_sha256(conflict_reviews)
	}

	require(
		approval["binding_sha256"] == object_sha256(binding),
		"Approval does not match reviewed evidence"
	)

	require(
		sha256(INTEGRATED) ==
		"f98fbb80162d7f2adf05803615315b7098c8439b5c4ab76bda4fecbdd0612294",
		"Integrated evaluator checksum mismatch"
	)

	integrated = load_module("ep003_integrated", INTEGRATED)

	integrated.verify_dependencies()

	detection = evidence["detection"]

	categories = {
		g["detected_gap_id"]: g["gap_type"]
		for g in detection["detected_gaps"]
	}

	delegated_ids = [
		d["local_decision_id"]
		for d in detection["delegated_decisions"]
	]

	records, assignment = integrated.integrate_assignment(
		adjudication, list(categories)
	)

	# Researcher approval must apply to the final assignment,
	# rather than a preliminary assignment silently modified
	# by the evaluation engine.


	original_records = adjudication["adjudication_records"]

	original_by_id = {
		r["detected_gap_id"]: r
		for r in original_records
	}

	selected = assignment["selected_correspondences"]

	unmatched = set(
		assignment["unmatched_eligible_detection_ids"]
	)

	reviewed_unmatched = []

	for index, record in enumerate(records):
		detection_id = record["detected_gap_id"]
		original = original_by_id[detection_id]

		if detection_id not in unmatched:
			require(
				record == original,
				"Final assignment differs from approved adjudication"
			)
			continue

		require(
			bool(original["rationale"].strip()),
			"Unmatched correspondence requires researcher rationale"
		)

		if original["status"] == "DUPLICATE":
			target = original["duplicate_of"]

			require(
				target in selected,
				"Duplicate must refer to a credited detection"
			)

			require(
				selected[target] in
				assignment["eligible_correspondences"][detection_id],
				"Duplicate correspondence lacks eligible shared reference"
			)

			require(
				original["selected_reference_gap_id"] is None,
				"Duplicate cannot receive independent reference credit"
			)

		elif original["status"] == "INDETERMINATE":
			require(
				original["selected_reference_gap_id"] is None
				and original["duplicate_of"] is None,
				"Indeterminate correspondence cannot receive credit"
			)

		else:
			raise ValueError(
				"Unmatched eligible detection requires explicit review"
			)

		records[index] = deepcopy(original)
		reviewed_unmatched.append(detection_id)

	require(
		set(reviewed_unmatched) == unmatched,
		"Incomplete unmatched correspondence review"
	)

	assignment["researcher_reviewed_unmatched_ids"] = sorted(
		reviewed_unmatched
	)

	delegation = integrated.validate_delegation(
		delegated_ids,
		delegation_assessments,
		records,
		conflict_reviews
	)

	require(
		not delegation["unreviewed_conflict_ids"],
		"Unreviewed contradictory delegation evidence"
	)

	legacy = deepcopy(adjudication)
	legacy["delegation_recognition"] = []

	for record in legacy["adjudication_records"]:
		outside = record.pop(
			"outside_predefined_controls", False
		)

		if record["status"] == "DELEGATION_ERROR" and outside:
			record["status"] = "FALSE_POSITIVE"

		if record["status"] == "FULL_MATCH":
			actual_agreement = (
				"AGREEMENT"
				if categories[record["detected_gap_id"]] == "omission"
				else "DISAGREEMENT"
			)

			require(
				record["category_agreement"] == actual_agreement,
				"Category agreement differs from original prediction"
			)

	for assessment in delegation_assessments:
		for control in assessment["control_ids"]:
			legacy["delegation_recognition"].append({
				"local_decision_id":
					assessment["local_decision_id"],
				"control_id": control,
				"assessment": assessment["validity"],
				"rationale": assessment["rationale"]
			})

	represented_delegations = sorted({
		r["local_decision_id"]
		for r in legacy["delegation_recognition"]
	})

	projection = integrated.load_module(
		"ep003_projection",
		"evaluation/reference_projection_v1_0_0.py"
	)

	metric_engine = integrated.load_module(
		"ep003_metrics",
		"evaluation/compute_detection_metrics_v1_0_0.py"
	)

	projections = projection.project_all(
		legacy,
		list(categories),
		represented_delegations,
		allow_draft=False
	)

	results = metric_engine.compute_all_configurations(
		projections,
		allow_draft=False
	)

	for config, result in results.items():
		references = {
			g: "omission"
			for g in integrated.CONFIGURATIONS[config]
		}

		selected = {
			d: g
			for d, g in
			assignment["selected_correspondences"].items()
			if g in references
		}

		require(
			result["counts"]["TP"] == len(selected),
			"Reference accounting mismatch"
		)

		require(
			result["metrics"]["DCER"] == delegation["DCER"]
			and result["metrics"]["DCRR"] == delegation["DCRR"],
			"Delegation metric mismatch"
		)

		result["category_metrics"] = integrated.category_metrics(
			categories, references, selected
		)

		result["delegation_diagnostics"] = deepcopy(delegation)

	return {
		"evaluation_version": "1.0.0",
		"evidence_class": "EMPIRICAL",
		"session_id": session_id,
		"treatment": evidence["treatment"],
		"binding": binding,
		"researcher_approval": deepcopy(approval),
		"assignment": assignment,
		"configurations": results,
		"semantic_review_mode": adjudication["review_mode"],
		"independent_validation_established": False
	}
