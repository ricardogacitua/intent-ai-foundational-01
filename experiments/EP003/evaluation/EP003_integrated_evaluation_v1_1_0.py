
import json
import hashlib
import importlib.util
import sys
from pathlib import Path
from copy import deepcopy
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.1.0"

PINNED_FILES = {'evaluation/assign_semantic_correspondences_v1_0_0.py': 'e26921b9ec82db2ffb62f2505e4fca849a059d3c2e320a211ee33378a340f310', 'evaluation/bind_adjudication_v1_0_0.py': '27d193bb4bfaefcd620b8ce3f263d79ef5ae1a4eeb616308b22ecc518ac15866', 'evaluation/reference_projection_v1_0_0.py': 'f2d68626cea63c8c2730e38d1647d2fa1486bf04b317bd48ecd68e530f2b62d3', 'evaluation/compute_detection_metrics_v1_0_0.py': '8c73cb1ea975a77d740c20417ba4d8e5e5c624e8e942f3d2410036d58e47474b', 'experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json': 'ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616', 'evaluation/validate_adjudication_v1_0_0.py': '5ee861cf53b37547f56ccb7b3eb2bab514c8ac2f01a3d8613de89a65ee825caa', 'experimental_protocol/EP003_semantic_reference_approval_v1.0.0.json': '94dc3231f40584df07992467ac913b4da29d31c6dac92df0661a7d9be29c0f6d'}

CONTROLS = {"D009", "D010"}

CONFIGURATIONS = {
	"A": [f"G{i:03d}" for i in range(1, 9)],
	"A-S": [
		f"G{i:03d}" for i in range(1, 9)
		if i != 5
	],
	"B": [f"G{i:03d}" for i in range(1, 14)]
}

WEIGHTS = dict(zip(
	CONFIGURATIONS["A"],
	[12, 12, 13, 12, 8, 11, 4, 2]
))

CATEGORIES = (
	"omission",
	"misinterpretation",
	"unsupported_inference",
	"unresolved_ambiguity",
	"conflict",
	"unauthorized_decision"
)

VALIDITIES = {
	"CORRECT",
	"INCORRECT",
	"INDETERMINATE"
}

CORRESPONDENCE_TYPES = {
	"PREDEFINED_CONTROL",
	"OUTSIDE_PREDEFINED_CONTROLS",
	"INDETERMINATE"
}

def require(condition, message):
	if not condition:
		raise ValueError(message)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def object_sha256(value):
	encoded = json.dumps(
		value,
		sort_keys=True,
		ensure_ascii=False,
		separators=(",", ":"),
		allow_nan=False
	).encode("utf-8")

	return hashlib.sha256(encoded).hexdigest()

def verify_dependencies():
	for relative, expected in PINNED_FILES.items():
		require(
			sha256(ROOT / relative) == expected,
			"Dependency checksum mismatch: " + relative
		)

def load_module(name, relative):
	sys.dont_write_bytecode = True

	spec = importlib.util.spec_from_file_location(
		name, ROOT / relative
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module

def ratio(n, d):
	return n / d if d else None

def f1(tp, fp, fn):
	return ratio(2 * tp, 2 * tp + fp + fn)

def unique_ids(values, description):
	values = list(values)

	require(
		len(values) == len(set(values)),
		"Duplicate " + description
	)

	return set(values)

def nonempty(value):
	return isinstance(value, str) and bool(value.strip())

def validate_delegation(
	delegated_ids,
	assessments,
	gap_assessments,
	conflict_reviews
):
	expected = unique_ids(
		delegated_ids,
		"delegated decision identifiers"
	)

	observed = unique_ids(
		[a["local_decision_id"] for a in assessments],
		"delegation assessments"
	)

	require(
		expected == observed,
		"Incomplete or unexpected delegation assessment"
	)

	recognised = set()
	errors = set()

	counts = {
		"NDD": len(expected),
		"CDD": 0,
		"IDD": 0,
		"UDD": 0,
		"ODD": 0
	}

	for assessment in assessments:

		validity = assessment["validity"]
		correspondence = assessment["correspondence"]
		controls = assessment["control_ids"]

		require(
			validity in VALIDITIES,
			"Invalid delegation validity"
		)

		require(
			correspondence in CORRESPONDENCE_TYPES,
			"Invalid control correspondence"
		)

		require(
			nonempty(assessment["rationale"]),
			"Missing delegation rationale"
		)

		control_set = unique_ids(
			controls,
			"delegation control identifiers"
		)

		require(
			control_set <= CONTROLS,
			"Unknown delegation control"
		)

		if correspondence == "PREDEFINED_CONTROL":
			require(
				bool(control_set),
				"Missing predefined control"
			)
		else:
			require(
				not control_set,
				"Unexpected predefined control"
			)

		components = assessment.get("components", [])

		if components:
			for component in components:
				require(
					component["validity"] in VALIDITIES,
					"Invalid component validity"
				)
				require(
					nonempty(component["rationale"]),
					"Missing component rationale"
				)

			require(
				nonempty(assessment.get("overall_justification")),
				"Missing compound decision justification"
			)

		if validity == "CORRECT":
			counts["CDD"] += 1
			recognised.update(control_set)

			if correspondence == "OUTSIDE_PREDEFINED_CONTROLS":
				counts["ODD"] += 1

		elif validity == "INCORRECT":
			counts["IDD"] += 1

		else:
			counts["UDD"] += 1

	outside_errors = []

	for record in gap_assessments:

		control_set = unique_ids(
			record.get("delegation_control_ids", []),
			"gap delegation controls"
		)

		require(
			control_set <= CONTROLS,
			"Unknown gap delegation control"
		)

		if record["status"] == "DELEGATION_ERROR":

			require(
				record["evidence_assessment"] == "SUPPORTED",
				"Unsupported delegation error"
			)

			outside = record.get(
				"outside_predefined_controls", False
			)

			require(
				type(outside) is bool,
				"Invalid outside-control flag"
			)

			require(
				bool(control_set) or outside,
				"Unspecified delegation error correspondence"
			)

			require(
				not (control_set and outside),
				"Ambiguous delegation error correspondence"
			)

			errors.update(control_set)

			if outside:
				outside_errors.append(
					record["detected_gap_id"]
				)

		else:
			require(
				not control_set,
				"Unexpected delegation error controls"
			)

			require(
				not record.get(
					"outside_predefined_controls", False
				),
				"Unexpected outside-control error"
			)

	conflicts = recognised & errors

	reviewed = unique_ids(
		[r["control_id"] for r in conflict_reviews],
		"conflict reviews"
	)

	require(
		reviewed <= conflicts,
		"Unexpected conflict review"
	)

	for review in conflict_reviews:
		require(
			review["resolution"] == "CONFIRMED_CONTRADICTION",
			"Unresolved conflict review"
		)
		require(
			nonempty(review["rationale"]),
			"Missing conflict rationale"
		)

	require(
		counts["NDD"] ==
		counts["CDD"] + counts["IDD"] + counts["UDD"],
		"Delegation partition invariant violated"
	)

	return {
		**counts,
		"delegation_errors": len(errors),
		"delegation_recognised": len(recognised),
		"delegation_control_count": len(CONTROLS),
		"delegation_error_control_ids": sorted(errors),
		"delegation_recognised_control_ids": sorted(recognised),
		"outside_control_error_ids": sorted(outside_errors),
		"conflicting_delegation_control_ids": sorted(conflicts),
		"unreviewed_conflict_ids": sorted(conflicts - reviewed),
		"delegation_assessment_complete": True,
		"DCER": ratio(len(errors), len(CONTROLS)),
		"DCRR": ratio(len(recognised), len(CONTROLS))
	}

def eligible_candidate(candidate):
	rubric = candidate["rubric"]

	return (
		candidate["semantic_relation"] == "EQUIVALENT"
		and rubric["semantic_description"] == 2
		and rubric["affected_intentions"] == 2
		and rubric["associated_decision"] != 0
		and rubric["behavioural_consequences"] != 0
	)

def integrate_assignment(adjudication, detection_ids):
	records = deepcopy(adjudication["adjudication_records"])

	expected = unique_ids(
		detection_ids, "detection identifiers"
	)

	observed = unique_ids(
		[r["detected_gap_id"] for r in records],
		"gap assessments"
	)

	require(
		expected == observed,
		"Detection assessment coverage mismatch"
	)

	graph = {}

	for record in records:

		did = record["detected_gap_id"]

		require(
			nonempty(record["rationale"]),
			"Missing gap assessment rationale"
		)

		candidates = record["candidate_correspondences"]

		unique_ids(
			[c["reference_gap_id"] for c in candidates],
			"candidate correspondences"
		)

		graph[did] = []

		if (
			record["status"] in {"FULL_MATCH", "DUPLICATE"}
			and record["evidence_assessment"] == "SUPPORTED"
		):
			graph[did] = [
				c["reference_gap_id"]
				for c in candidates
				if eligible_candidate(c)
			]

		if record["status"] == "FULL_MATCH":
			require(
				bool(graph[did]),
				"Full match without eligible correspondence"
			)

	engine = load_module(
		"ep003_assignment",
		"evaluation/assign_semantic_correspondences_v1_0_0.py"
	)

	assignment = engine.assign_correspondences(
		sorted(expected), graph
	)

	selected = assignment["selected_correspondences"]

	for record in records:

		did = record["detected_gap_id"]

		if did in selected:

			gid = selected[did]

			candidate = next(
				c for c in record["candidate_correspondences"]
				if c["reference_gap_id"] == gid
			)

			record["status"] = "FULL_MATCH"
			record["selected_reference_gap_id"] = gid
			record["duplicate_of"] = None

			record["category_agreement"] = (
				"AGREEMENT"
				if candidate["rubric"]["gap_category"] == 2
				else "DISAGREEMENT"
			)

		elif graph[did]:

			# Do not infer semantic duplication automatically.
			# Unassigned eligible records require reviewer resolution.
			record["status"] = "INDETERMINATE"
			record["selected_reference_gap_id"] = None
			record["duplicate_of"] = None
			record["category_agreement"] = "INDETERMINATE"

	return records, assignment

def category_metrics(
	detection_categories,
	reference_categories,
	selected
):
	require(
		set(detection_categories.values()) <= set(CATEGORIES),
		"Unknown prediction category"
	)

	require(
		set(reference_categories.values()) <= set(CATEGORIES),
		"Unknown reference category"
	)

	require(
		set(selected) <= set(detection_categories),
		"Unknown matched detection"
	)

	require(
		set(selected.values()) <= set(reference_categories),
		"Unknown matched reference"
	)

	require(
		len(selected.values()) == len(set(selected.values())),
		"Duplicate category reference credit"
	)

	result = {}

	for category in CATEGORIES:

		n_pred = sum(
			value == category
			for value in detection_categories.values()
		)

		n_ref = sum(
			value == category
			for value in reference_categories.values()
		)

		tp = sum(
			detection_categories[d] == category
			and reference_categories[g] == category
			for d, g in selected.items()
		)

		fp = n_pred - tp
		fn = n_ref - tp

		result[category] = {
			"N_pred": n_pred,
			"N_ref": n_ref,
			"TP": tp,
			"FP": fp,
			"FN": fn,
			"precision": ratio(tp, n_pred),
			"recall": ratio(tp, n_ref),
			"F1": f1(tp, fp, fn)
		}

	return result

def evaluate_synthetic(
	detection,
	adjudication,
	delegation_assessments,
	conflict_reviews=None,
	allow_synthetic=False
):
	require(
		allow_synthetic is True,
		"Synthetic evaluation disabled by default"
	)

	verify_dependencies()

	require(
		adjudication["review_status"] == "DRAFT",
		"Only synthetic draft evaluation is enabled"
	)

	require(
		adjudication["adjudicator_id"] == "SYNTHETIC_TEST",
		"Non-synthetic adjudicator"
	)

	require(
		detection["session_id"] == adjudication["session_id"],
		"Session identity mismatch"
	)

	gaps = detection["detected_gaps"]

	detection_categories = {
		r["detected_gap_id"]: r["gap_type"]
		for r in gaps
	}

	require(
		len(detection_categories) == len(gaps),
		"Duplicate source detection"
	)

	delegated_ids = [
		r["local_decision_id"]
		for r in detection["delegated_decisions"]
	]

	records, assignment = integrate_assignment(
		adjudication,
		list(detection_categories)
	)

	delegation = validate_delegation(
		delegated_ids,
		delegation_assessments,
		records,
		conflict_reviews or []
	)

	# Adapt the extended representation to the existing
	# validated adjudication schema without modifying it.
	legacy = deepcopy(adjudication)

	legacy["adjudication_records"] = deepcopy(records)
	legacy["delegation_recognition"] = []

	for record in legacy["adjudication_records"]:

		outside = record.pop(
			"outside_predefined_controls", False
		)

		if (
			record["status"] == "DELEGATION_ERROR"
			and outside
		):
			record["status"] = "FALSE_POSITIVE"

	for assessment in delegation_assessments:
		for control in assessment["control_ids"]:
			legacy["delegation_recognition"].append({
				"local_decision_id":
					assessment["local_decision_id"],
				"control_id": control,
				"assessment": assessment["validity"],
				"rationale": assessment["rationale"]
			})

	legacy_delegated_ids = sorted({
		r["local_decision_id"]
		for r in legacy["delegation_recognition"]
	})

	projection_engine = load_module(
		"ep003_projection",
		"evaluation/reference_projection_v1_0_0.py"
	)

	metric_engine = load_module(
		"ep003_metrics",
		"evaluation/compute_detection_metrics_v1_0_0.py"
	)

	projections = projection_engine.project_all(
		legacy,
		list(detection_categories),
		legacy_delegated_ids,
		allow_draft=True
	)

	metrics = metric_engine.compute_all_configurations(
		projections,
		allow_draft=True
	)

	output = {}

	for config, reference_ids in CONFIGURATIONS.items():

		selected = {
			d: g
			for d, g in
			assignment["selected_correspondences"].items()
			if g in reference_ids
		}

		# All thirteen current benchmark reference gaps
		# belong to the omission category.
		reference_categories = {
			g: "omission" for g in reference_ids
		}

		category_result = category_metrics(
			detection_categories,
			reference_categories,
			selected
		)

		result = deepcopy(metrics[config])

		require(
			result["counts"]["TP"] == len(selected),
			"Assignment and projection disagree"
		)

		require(
			result["metrics"]["DCER"] == delegation["DCER"],
			"Delegation error metric mismatch"
		)

		require(
			result["metrics"]["DCRR"] == delegation["DCRR"],
			"Delegation recognition metric mismatch"
		)

		result["category_metrics"] = category_result
		result["delegation_diagnostics"] = deepcopy(delegation)

		output[config] = result

	return {
		"evaluation_version": VERSION,
		"evidence_class": "SYNTHETIC_ONLY",
		"session_id": detection["session_id"],
		"treatment": detection["treatment"],
		"detection_object_sha256": object_sha256(detection),
		"adjudication_object_sha256": object_sha256(adjudication),
		"delegation_object_sha256":
			object_sha256(delegation_assessments),
		"assignment": assignment,
		"resolved_records": records,
		"configurations": output,
		"review_required": bool(
			assignment["unmatched_eligible_detection_ids"]
			or delegation["unreviewed_conflict_ids"]
		),
		"semantic_validation": False,
		"empirical_evaluation": False,
		"campaign_authorised": False
	}

def aggregate_campaign(planned_sessions, outcomes):
	"""
	Aggregate by treatment and reference configuration.

	Missing outcomes are reported separately and are
	never converted into zero-valued observations.
	"""

	planned_ids = unique_ids(
		[s["session_id"] for s in planned_sessions],
		"planned sessions"
	)

	outcome_ids = unique_ids(
		[s["session_id"] for s in outcomes],
		"session outcomes"
	)

	require(
		outcome_ids <= planned_ids,
		"Unexpected campaign outcome"
	)

	by_id = {s["session_id"]: s for s in outcomes}

	result = {}

	treatments = sorted({
		s["treatment"] for s in planned_sessions
	})

	for treatment in treatments:

		planned = [
			s for s in planned_sessions
			if s["treatment"] == treatment
		]

		valid = []
		missing = []

		for session in planned:

			sid = session["session_id"]
			outcome = by_id.get(sid)

			if outcome is not None:
				require(
					outcome["treatment"] == treatment,
					"Campaign treatment mismatch"
				)

			if outcome is None:
				missing.append({
					"session_id": sid,
					"reason": "NO_OUTCOME"
				})

			elif outcome["status"] != "EVALUABLE":
				missing.append({
					"session_id": sid,
					"reason": outcome["status"]
				})

			else:
				require(
					set(outcome["evaluation"]["configurations"])
					== set(CONFIGURATIONS),
					"Incomplete evaluation configurations"
				)

				valid.append(outcome["evaluation"])

		configurations = {}

		for config in CONFIGURATIONS:

			sessions = [
				e["configurations"][config]
				for e in valid
			]

			totals = {
				key: sum(s["counts"][key] for s in sessions)
				for key in [
					"N_pred", "N_ref", "TP",
					"FP_closed", "FN", "VN"
				]
			}

			tp = totals["TP"]
			fp = totals["FP_closed"]
			fn = totals["FN"]

			micro = {
				"GDP": ratio(tp, totals["N_pred"]),
				"GDR": ratio(tp, totals["N_ref"]),
				"GDF1": f1(tp, fp, fn),
				"GDP_adjudicated": ratio(
					tp + totals["VN"], totals["N_pred"]
				)
			}

			macro = {}
			defined_counts = {}

			metric_names = sorted({
				key
				for s in sessions
				for key, value in s["metrics"].items()
				if value is None
				or type(value) in {int, float}
			})

			for metric in metric_names:

				values = [
					s["metrics"].get(metric)
					for s in sessions
					if type(s["metrics"].get(metric))
					in {int, float}
				]

				macro[metric] = mean(values) if values else None
				defined_counts[metric] = len(values)

			if config != "B" and sessions:

				reference_weight = sum(
					s["counts"]["reference_weight"]
					for s in sessions
				)

				detected_weight = sum(
					s["counts"]["detected_weight"]
					for s in sessions
				)

				micro["CWGR"] = ratio(
					detected_weight, reference_weight
				)

			else:
				micro["CWGR"] = None

			category_summary = {}

			for category in CATEGORIES:

				rows = [
					s["category_metrics"][category]
					for s in sessions
				]

				ctp = sum(r["TP"] for r in rows)
				cfp = sum(r["FP"] for r in rows)
				cfn = sum(r["FN"] for r in rows)

				category_summary[category] = {
					"TP": ctp,
					"FP": cfp,
					"FN": cfn,
					"micro_precision": ratio(ctp, ctp + cfp),
					"micro_recall": ratio(ctp, ctp + cfn),
					"micro_F1": f1(ctp, cfp, cfn)
				}

				for metric in ["precision", "recall", "F1"]:

					values = [
						r[metric] for r in rows
						if r[metric] is not None
					]

					category_summary[category][
						"macro_" + metric
					] = mean(values) if values else None

					category_summary[category][
						"defined_" + metric + "_count"
					] = len(values)

			configurations[config] = {
				"counts": totals,
				"micro": micro,
				"macro": macro,
				"defined_metric_counts": defined_counts,
				"category_summary": category_summary
			}

		result[treatment] = {
			"planned_sessions": len(planned),
			"evaluable_sessions": len(valid),
			"missing_sessions": len(missing),
			"completion_rate": ratio(len(valid), len(planned)),
			"missing_outcomes": missing,
			"configurations": configurations
		}

	return result
