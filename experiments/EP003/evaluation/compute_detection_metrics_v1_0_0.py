import math
import hashlib

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PINNED_FILES = {'experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json': 'ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616', 'evaluation/reference_projection_v1_0_0.py': 'f2d68626cea63c8c2730e38d1647d2fa1486bf04b317bd48ecd68e530f2b62d3', 'analysis/EP003_reference_projection_validation_v1.0.0.json': '7fd52ae5cfc0f6d2cf14a15a14727275b32ac71b24856a01788966e7a8572db0'}

METRIC_VERSION = "1.0.0"


def verify_dependencies():
	for relative, expected in PINNED_FILES.items():
		actual = hashlib.sha256(
			(ROOT / relative).read_bytes()
		).hexdigest()

		if actual != expected:
			raise ValueError(
				f"Dependency checksum mismatch: {relative}"
			)


def ratio(numerator, denominator):
	if denominator == 0:
		return None

	return numerator / denominator


def require_count(name, value):
	if type(value) is not int or value < 0:
		raise ValueError(
			f"Invalid nonnegative integer count: {name}"
		)

	return value


def require_weight(name, value):
	if type(value) not in (int, float):
		raise ValueError(f"Invalid weight: {name}")

	if not math.isfinite(value) or value < 0:
		raise ValueError(f"Invalid weight: {name}")

	return value


def compute_core_metrics(
	n_ref,
	n_pred,
	tp,
	fp_closed,
	fn,
	vn,
	reference_weight=None,
	detected_weight=None,
	indeterminate_count=0
):
	counts = {
		"N_ref": n_ref,
		"N_pred": n_pred,
		"TP": tp,
		"FP_closed": fp_closed,
		"FN": fn,
		"VN": vn,
		"indeterminate_count": indeterminate_count
	}

	for name, value in counts.items():
		require_count(name, value)

	if tp + fn != n_ref:
		raise ValueError(
			"Reference accounting mismatch"
		)

	if tp + fp_closed != n_pred:
		raise ValueError(
			"Prediction accounting mismatch"
		)

	if tp + vn + indeterminate_count > n_pred:
		raise ValueError(
			"Adjudicated credit accounting mismatch"
		)

	if (
		(reference_weight is None)
		!= (detected_weight is None)
	):
		raise ValueError(
			"Incomplete consequence weight information"
		)

	if reference_weight is None:
		cwgr = None
		cwgr_status = "WEIGHTS_UNAVAILABLE"

	else:
		require_weight(
			"reference_weight",
			reference_weight
		)

		require_weight(
			"detected_weight",
			detected_weight
		)

		if detected_weight > reference_weight:
			raise ValueError(
				"Detected weight exceeds reference weight"
			)

		if tp == 0 and detected_weight != 0:
			raise ValueError(
				"Weight credited without true positives"
			)

		if fn == 0 and detected_weight != reference_weight:
			raise ValueError(
				"Complete recall weight mismatch"
			)

		cwgr = ratio(
			detected_weight,
			reference_weight
		)

		cwgr_status = (
			"DEFINED"
			if cwgr is not None
			else "ZERO_REFERENCE_WEIGHT"
		)

	return {
		"GDP": ratio(tp, n_pred),
		"GDR": ratio(tp, n_ref),
		"GDF1": ratio(
			2 * tp,
			n_pred + n_ref
		),
		"CWGR": cwgr,
		"CWGR_status": cwgr_status,
		"GDP_adjudicated": ratio(
			tp + vn,
			n_pred
		),
		"GDP_adjudicated_upper_bound": ratio(
			tp + vn + indeterminate_count,
			n_pred
		)
	}


def compute_session_metrics(
	projection,
	allow_draft=False
):
	verify_dependencies()

	if (
		projection["review_status"] != "APPROVED"
		and not allow_draft
	):
		raise ValueError(
			"Unapproved adjudication"
		)

	if not projection[
		"delegation_assessment_complete"
	]:
		raise ValueError(
			"Incomplete delegation assessment"
		)

	n_ref = projection["N_ref"]
	n_pred = projection["N_pred"]
	tp = projection["TP"]

	metrics = compute_core_metrics(
		n_ref=n_ref,
		n_pred=n_pred,
		tp=tp,
		fp_closed=projection["FP_closed"],
		fn=projection["FN"],
		vn=projection["VN"],
		reference_weight=projection[
			"reference_weight"
		],
		detected_weight=projection[
			"detected_weight"
		],
		indeterminate_count=projection[
			"indeterminate_count"
		]
	)

	agreements = require_count(
		"category_agreements",
		projection["category_agreements"]
	)

	disagreements = require_count(
		"category_errors",
		projection["category_errors"]
	)

	if agreements + disagreements != tp:
		raise ValueError(
			"Category accounting mismatch"
		)

	control_count = require_count(
		"delegation_control_count",
		projection["delegation_control_count"]
	)

	errors = require_count(
		"delegation_errors",
		projection["delegation_errors"]
	)

	recognised = require_count(
		"delegation_recognised",
		projection["delegation_recognised"]
	)

	if control_count != 2:
		raise ValueError(
			"Unexpected delegation control count"
		)

	if errors > control_count:
		raise ValueError(
			"Delegation error count exceeds controls"
		)

	if recognised > control_count:
		raise ValueError(
			"Delegation recognition count exceeds controls"
		)

	conflicts = projection[
		"conflicting_delegation_control_ids"
	]

	metrics.update({
		"DCER": ratio(errors, control_count),
		"DCRR": ratio(recognised, control_count),
		"GCA": ratio(
			agreements,
			agreements + disagreements
		),
		"delegation_conflict_count": len(conflicts)
	})

	undefined_metrics = [
		name
		for name, value in metrics.items()
		if value is None
	]

	return {
		"metric_version": METRIC_VERSION,
		"session_id": projection["session_id"],
		"configuration": projection["configuration"],
		"review_status": projection["review_status"],
		"review_mode": projection["review_mode"],
		"masking_status": projection["masking_status"],
		"primary_outcome": (
			projection["configuration"] == "A"
		),
		"counts": {
			"N_ref": n_ref,
			"N_pred": n_pred,
			"TP": tp,
			"FP_closed": projection["FP_closed"],
			"FN": projection["FN"],
			"VN": projection["VN"],
			"indeterminate_count": projection[
				"indeterminate_count"
			],
			"reference_weight": projection[
				"reference_weight"
			],
			"detected_weight": projection[
				"detected_weight"
			],
			"category_agreements": agreements,
			"category_errors": disagreements,
			"delegation_errors": errors,
			"delegation_recognised": recognised,
			"delegation_control_count": control_count
		},
		"metrics": metrics,
		"undefined_metrics": undefined_metrics,
		"delegation_conflicts": conflicts,
		"delegation_review_required": bool(conflicts),
		"independent_validation_established": False,
		"metric_computation_performed": True
	}


def compute_all_configurations(
	projections,
	allow_draft=False
):
	if set(projections) != {"A", "A-S", "B"}:
		raise ValueError(
			"Incomplete reference configurations"
		)

	sessions = {
		p["session_id"]
		for p in projections.values()
	}

	if len(sessions) != 1:
		raise ValueError(
			"Projection session mismatch"
		)

	for name, projection in projections.items():
		if projection["configuration"] != name:
			raise ValueError(
				"Projection configuration mismatch"
			)

	prediction_counts = {
		p["N_pred"]
		for p in projections.values()
	}

	if len(prediction_counts) != 1:
		raise ValueError(
			"Prediction denominator mismatch"
		)

	credits = {
		p["TP"] + p["VN"]
		for p in projections.values()
	}

	if len(credits) != 1:
		raise ValueError(
			"Adjudicated credit invariance violated"
		)

	return {
		name: compute_session_metrics(
			projections[name],
			allow_draft=allow_draft
		)
		for name in ["A", "A-S", "B"]
	}
