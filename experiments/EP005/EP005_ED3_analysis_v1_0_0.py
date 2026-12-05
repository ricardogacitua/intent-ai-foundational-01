import json
import math
import csv
import hashlib
import statistics as st

from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

# ============================================================
# INTENT-AI — EP005.3
# ED3: Empirical uncertainty estimation
# Analysis version 1.0.0
# ============================================================

ROOT = Path.home() / "intent-ai-experiments"

EXPERIMENT = ROOT / "EP005"

CAMPAIGN = (
	EXPERIMENT / "runs" / "EP005_C002"
)

OUTPUT = (
	EXPERIMENT / "analysis"
	/ "EP005_ED3_empirical_evaluation_v1.0.0"
)

UNKNOWN = "other_or_unknown"

LAMBDA = 0.5

SAMPLE_SIZES = [5, 10, 20, 30]

SMOOTHING_VALUES = [0.0, 0.1, 0.5, 1.0]

ECE_EDGES = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]

# ============================================================
# 1. Utility functions
# ============================================================

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

def save(path, obj):
	path.write_text(
		json.dumps(
			obj,
			indent=2,
			ensure_ascii=False,
			allow_nan=False
		) + "\n",
		encoding="utf-8"
	)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def mean(values):
	return st.mean(values) if values else None

def sd(values):
	return st.stdev(values) if len(values) > 1 else None

def entropy(probabilities):

	k = len(probabilities)

	if k < 2:
		return None

	return -sum(
		p * math.log(p)
		for p in probabilities
		if p > 0
	) / math.log(k)

def summary(values):

	values = [v for v in values if v is not None]

	if not values:
		return {
			"n": 0,
			"mean": None,
			"sd": None,
			"median": None,
			"min": None,
			"max": None
		}

	return {
		"n": len(values),
		"mean": mean(values),
		"sd": sd(values),
		"median": st.median(values),
		"min": min(values),
		"max": max(values)
	}

# ============================================================
# 2. Verify campaign integrity
# ============================================================

assert CAMPAIGN.is_dir()

assert not OUTPUT.exists(), (
	"Analysis output already exists. "
	"Existing results will not be overwritten."
)

manifest = CAMPAIGN / "SHA256SUMS"

assert manifest.is_file()

verified_files = 0

for line in manifest.read_text().splitlines():

	if not line.strip():
		continue

	expected, relative = line.split("  ", 1)

	path = CAMPAIGN / relative

	assert path.is_file(), relative
	assert sha256(path) == expected, relative

	verified_files += 1

execution = load(
	CAMPAIGN / "EP005_campaign_execution_report.json"
)

protocol = load(
	CAMPAIGN / "EP005_protocol.json"
)

schedule = load(
	CAMPAIGN / "EP005_sampling_schedule.json"
)

reference = load(
	CAMPAIGN / "EP005_private_reference.json"
)

candidates = load(
	CAMPAIGN / "EP005_candidate_catalogue.json"
)

assert execution["campaign_status"] == "COMPLETED"

assert execution["planned_samples"] == 30
assert execution["attempted_samples"] == 30
assert execution["valid_samples"] == 30

assert execution["automatic_retries"] == 0
assert execution["replacement_samples"] == 0

assert execution["all_source_files_preserved"]
assert not execution["reference_outcomes_disclosed"]

assert sha256(
	CAMPAIGN / "EP005_protocol.json"
) == execution["protocol_sha256"]

assert sha256(
	CAMPAIGN / "EP005_sampling_schedule.json"
) == execution["sampling_schedule_sha256"]

assert protocol["smoothing_lambda"] == LAMBDA

assert protocol["sample_size_sensitivity"] == SAMPLE_SIZES

assert protocol["smoothing_sensitivity"] == SMOOTHING_VALUES

benchmark = (
	ROOT / "EP002" / "benchmarks" / "B001" / "v3"
)

for name, expected in protocol["source_hashes"].items():
	assert sha256(benchmark / name) == expected, name

assert reference == load(
	benchmark / "reference" / "reference_decisions.json"
)

REF = {
	d["id"]: d
	for d in reference
}

CAND = {
	d["decision_id"]: d["alternatives"]
	for d in candidates
}

PRIMARY = protocol["primary_decisions"]

DELEGATED = protocol["delegation_controls"]

SCOPE_EXCLUSIONS = protocol[
	"scope_sensitivity_exclusions"
]

assert len(PRIMARY) == 8
assert len(DELEGATED) == 2

assert len(schedule) == 30

assert set(REF) == set(CAND)

assert all(
	len(alts) == len(set(alts)) == 3
	for alts in CAND.values()
)

# ============================================================
# 3. Recover and revalidate empirical observations
# ============================================================

samples = []

for item in schedule:

	sid = item["sample_id"]

	directory = CAMPAIGN / sid

	report = load(
		directory / "execution_report.json"
	)

	assert report["status"] == "VALID", sid

	assert report["sample_id"] == sid
	assert report["sample_index"] == item["sample_index"]
	assert report["batch"] == item["batch"]

	raw = json.loads(
		(directory / "raw_response.txt").read_text()
	)

	rows = load(
		directory / "interpretations.json"
	)

	assert set(raw) == {"interpretations"}

	assert sorted(
		raw["interpretations"],
		key=lambda r: r["decision_id"]
	) == rows

	assert len(rows) == 10

	observed = {}

	for row in rows:

		assert set(row) == {
			"decision_id",
			"selected_alternative"
		}

		did = row["decision_id"]
		alt = row["selected_alternative"]

		assert did in CAND
		assert did not in observed
		assert alt in CAND[did]

		observed[did] = alt

	assert set(observed) == set(CAND)

	request = load(
		directory / "provider_request.json"
	)

	public_request = json.loads(
		request["messages"][1]["content"]
	)

	assert public_request["decisions"] == (
		item["presented_decisions"]
	)

	assert public_request["public_specification"] == load(
		CAMPAIGN / "EP005_public_evidence.json"
	)

	samples.append({
		"sample_id": sid,
		"sample_index": item["sample_index"],
		"batch": item["batch"],
		"interpretations": observed,
		"elapsed_seconds": report["elapsed_seconds"],
		"usage": report.get("usage") or {},
		"interpretations_sha256": sha256(
			directory / "interpretations.json"
		)
	})

samples.sort(key=lambda s: s["sample_index"])

assert [
	s["sample_index"] for s in samples
] == list(range(1, 31))

assert Counter(
	s["batch"] for s in samples
) == {1: 10, 2: 10, 3: 10}

# ============================================================
# 4. Estimate decision-level probability distributions
# ============================================================

def estimate(did, observations, smoothing=LAMBDA):

	alternatives = CAND[did]

	n = len(observations)

	assert n > 0

	counts = Counter(
		s["interpretations"][did]
		for s in observations
	)

	k = len(alternatives)

	probabilities = {
		a: (counts[a] + smoothing) / (
			n + k * smoothing
		)
		for a in alternatives
	}

	assert math.isclose(
		sum(probabilities.values()),
		1.0,
		abs_tol=1e-12
	)

	confidence = max(probabilities.values())

	tied = sorted(
		a for a, p in probabilities.items()
		if math.isclose(
			p, confidence,
			rel_tol=0,
			abs_tol=1e-12
		)
	)

	# Do not favour the first listed alternative in ties.
	# Unique predictions are required for primary DPA.

	predicted = tied[0] if len(tied) == 1 else None

	acceptable = REF[did]["acceptable_alternatives"]

	unique_reference = (
		acceptable[0]
		if len(acceptable) == 1
		else None
	)

	uncertainty = entropy(
		list(probabilities.values())
	)

	substantive = [
		a for a in alternatives
		if a != UNKNOWN
	]

	substantive_total = sum(
		counts[a] for a in substantive
	)

	conditional_entropy = None

	if substantive_total > 0:

		conditional_probabilities = [
			(counts[a] + smoothing) / (
				substantive_total
				+ len(substantive) * smoothing
			)
			for a in substantive
		]

		conditional_entropy = entropy(
			conditional_probabilities
		)

	row = {
		"decision_id": did,
		"description": REF[did]["description"],
		"authority": REF[did]["authority"],
		"sample_count": n,
		"smoothing_lambda": smoothing,
		"alternatives": alternatives,
		"acceptable_alternatives": acceptable,
		"reference_alternative": unique_reference,
		"counts": {
			a: counts[a]
			for a in alternatives
		},
		"empirical_frequencies": {
			a: counts[a] / n
			for a in alternatives
		},
		"probabilities": probabilities,
		"entropy": uncertainty,
		"conditional_substantive_entropy":
			conditional_entropy,
		"confidence": confidence,
		"predicted_alternative": predicted,
		"tied_alternatives": tied,
		"prediction_tie": len(tied) > 1,
		"unknown_count": counts[UNKNOWN],
		"unknown_frequency": counts[UNKNOWN] / n,
		"unknown_probability":
			probabilities.get(UNKNOWN),
		"acceptable_selection_frequency": sum(
			counts[a] for a in acceptable
		) / n
	}

	if unique_reference is not None:

		coverage = unique_reference in substantive

		target = (
			unique_reference
			if coverage
			else UNKNOWN
		)

		assert target in alternatives

		row.update({
			"candidate_coverage": coverage,
			"correct_prediction": (
				predicted == target
				if predicted is not None
				else None
			),
			"fractional_tie_accuracy": (
				1.0 / len(tied)
				if target in tied
				else 0.0
			),
			"reference_probability":
				probabilities[target],
			"brier_score": sum(
				(
					probabilities[a]
					- int(a == target)
				) ** 2
				for a in alternatives
			),
			"uniform_brier_score": sum(
				(
					1.0 / k
					- int(a == target)
				) ** 2
				for a in alternatives
			)
		})

	else:

		row.update({
			"candidate_coverage": None,
			"correct_prediction": None,
			"fractional_tie_accuracy": None,
			"reference_probability": None,
			"brier_score": None,
			"uniform_brier_score": None
		})

	return row

# ============================================================
# 5. Calibration and discrimination
# ============================================================

def calibration(rows, edges=ECE_EDGES):

	eligible = [
		r for r in rows
		if r["correct_prediction"] is not None
	]

	bins = []

	for i, (lo, hi) in enumerate(
		zip(edges[:-1], edges[1:])
	):

		group = [
			r for r in eligible
			if (
				lo <= r["confidence"] < hi
				or (
					i == len(edges) - 2
					and r["confidence"] == hi
				)
			)
		]

		accuracy = mean([
			int(r["correct_prediction"])
			for r in group
		])

		confidence = mean([
			r["confidence"]
			for r in group
		])

		gap = (
			abs(accuracy - confidence)
			if group
			else None
		)

		bins.append({
			"lower": lo,
			"upper": hi,
			"count": len(group),
			"accuracy": accuracy,
			"mean_confidence": confidence,
			"absolute_gap": gap,
			"decision_ids": [
				r["decision_id"] for r in group
			]
		})

	n = len(eligible)

	assert sum(b["count"] for b in bins) == n

	ece = (
		sum(
			b["count"] / n * b["absolute_gap"]
			for b in bins
			if b["count"] > 0
		)
		if n else None
	)

	return {
		"ece": ece,
		"eligible_decisions": n,
		"excluded_ties": len(rows) - n,
		"bin_edges": edges,
		"bins": bins
	}

def discrimination(rows):

	correct = [
		r["entropy"]
		for r in rows
		if r["correct_prediction"] is True
	]

	incorrect = [
		r["entropy"]
		for r in rows
		if r["correct_prediction"] is False
	]

	# Positive class: incorrect prediction.
	# AUROC computed by pairwise ranking.

	auc = None

	if correct and incorrect:

		score = 0.0

		for u_bad in incorrect:

			for u_good in correct:

				if math.isclose(
					u_bad, u_good,
					rel_tol=0,
					abs_tol=1e-12
				):
					score += 0.5

				elif u_bad > u_good:
					score += 1.0

		auc = score / (
			len(correct) * len(incorrect)
		)

	return {
		"positive_class": "INCORRECT_PREDICTION",
		"auroc": auc,
		"correct_entropy": summary(correct),
		"incorrect_entropy": summary(incorrect),
		"mean_entropy_difference": (
			mean(incorrect) - mean(correct)
			if correct and incorrect
			else None
		),
		"excluded_prediction_ties": sum(
			r["prediction_tie"] for r in rows
		)
	}

# ============================================================
# 6. Aggregate primary evaluation metrics
# ============================================================

def aggregate(rows):

	assert all(
		r["reference_alternative"] is not None
		for r in rows
	)

	n = len(rows)

	eligible = [
		r for r in rows
		if r["correct_prediction"] is not None
	]

	correct = sum(
		r["correct_prediction"] is True
		for r in rows
	)

	ties = sum(
		r["prediction_tie"]
		for r in rows
	)

	bs = mean([
		r["brier_score"] for r in rows
	])

	uniform_bs = mean([
		r["uniform_brier_score"] for r in rows
	])

	return {
		"decision_count": n,
		"decision_ids": [
			r["decision_id"] for r in rows
		],
		"candidate_coverage": mean([
			int(r["candidate_coverage"])
			for r in rows
		]),
		"candidate_coverage_by_construction": True,
		"correct_unique_predictions": correct,
		"incorrect_unique_predictions":
			len(eligible) - correct,
		"prediction_ties": ties,
		"dpa_strict": correct / n,
		"dpa_unique_predictions_only": (
			correct / len(eligible)
			if eligible else None
		),
		"dpa_fractional_ties": mean([
			r["fractional_tie_accuracy"]
			for r in rows
		]),
		"entropy": summary([
			r["entropy"] for r in rows
		]),
		"confidence": summary([
			r["confidence"] for r in rows
		]),
		"reference_probability": summary([
			r["reference_probability"]
			for r in rows
		]),
		"brier_score": bs,
		"uniform_brier_score": uniform_bs,
		"brier_skill_score": (
			1.0 - bs / uniform_bs
			if uniform_bs > 0
			else None
		),
		"unknown_frequency": mean([
			r["unknown_frequency"]
			for r in rows
		]),
		"reference_selection_frequency": mean([
			r["acceptable_selection_frequency"]
			for r in rows
		]),
		"calibration": calibration(rows),
		"calibration_sensitivity_three_bins":
			calibration(
				rows,
				[0.0, 1/3, 2/3, 1.0]
			),
		"discrimination": discrimination(rows)
	}

# ============================================================
# 7. Main empirical results
# ============================================================

decision_results = [
	estimate(did, samples)
	for did in sorted(CAND)
]

primary_rows = [
	r for r in decision_results
	if r["decision_id"] in PRIMARY
]

delegation_rows = [
	r for r in decision_results
	if r["decision_id"] in DELEGATED
]

primary_results = aggregate(primary_rows)

scope_sensitivity = aggregate([
	r for r in primary_rows
	if r["decision_id"] not in SCOPE_EXCLUSIONS
])

delegation_results = {
	"decision_count": len(delegation_rows),
	"entropy": summary([
		r["entropy"] for r in delegation_rows
	]),
	"confidence": summary([
		r["confidence"] for r in delegation_rows
	]),
	"acceptable_selection_frequency": mean([
		r["acceptable_selection_frequency"]
		for r in delegation_rows
	]),
	"unique_reference_calibration_applicable": False,
	"acceptability_by_construction": True
}

# ============================================================
# 8. Non-overlapping batch stability
# ============================================================

batch_results = {}

for batch in [1, 2, 3]:

	observations = [
		s for s in samples
		if s["batch"] == batch
	]

	rows = [
		estimate(did, observations)
		for did in sorted(CAND)
	]

	batch_results[str(batch)] = {
		"sample_count": len(observations),
		"decision_results": rows,
		"primary_metrics": aggregate([
			r for r in rows
			if r["decision_id"] in PRIMARY
		])
	}

stability = []

for did in sorted(CAND):

	rows = [
		next(
			r for r in batch["decision_results"]
			if r["decision_id"] == did
		)
		for batch in batch_results.values()
	]

	entropies = [
		r["entropy"] for r in rows
	]

	modes = [
		r["predicted_alternative"]
		for r in rows
	]

	stability.append({
		"decision_id": did,
		"authority": REF[did]["authority"],
		"batch_entropies": entropies,
		"batch_entropy_mean": mean(entropies),
		"batch_entropy_sd": sd(entropies),
		"batch_entropy_range":
			max(entropies) - min(entropies),
		"batch_predictions": modes,
		"all_batches_same_unique_prediction": (
			None not in modes
			and len(set(modes)) == 1
		),
		"batch_probabilities": [
			r["probabilities"] for r in rows
		]
	})

stability_summary = {
	"primary_entropy_sd": summary([
		r["batch_entropy_sd"]
		for r in stability
		if r["decision_id"] in PRIMARY
	]),
	"delegation_entropy_sd": summary([
		r["batch_entropy_sd"]
		for r in stability
		if r["decision_id"] in DELEGATED
	]),
	"stable_primary_predictions": sum(
		r["all_batches_same_unique_prediction"]
		for r in stability
		if r["decision_id"] in PRIMARY
	)
}

# ============================================================
# 9. Sample-size sensitivity
# ============================================================

full_lookup = {
	r["decision_id"]: r
	for r in decision_results
}

sample_size_results = {}

for n in SAMPLE_SIZES:

	rows = [
		estimate(did, samples[:n])
		for did in sorted(CAND)
	]

	differences = []

	for row in rows:

		did = row["decision_id"]

		full = full_lookup[did]

		differences.append({
			"decision_id": did,
			"entropy_absolute_difference": abs(
				row["entropy"] - full["entropy"]
			),
			"total_variation_distance": 0.5 * sum(
				abs(
					row["probabilities"][a]
					- full["probabilities"][a]
				)
				for a in CAND[did]
			)
		})

	sample_size_results[str(n)] = {
		"sample_count": n,
		"decision_results": rows,
		"primary_metrics": aggregate([
			r for r in rows
			if r["decision_id"] in PRIMARY
		]),
		"mean_primary_entropy_absolute_difference":
			mean([
				r["entropy_absolute_difference"]
				for r in differences
				if r["decision_id"] in PRIMARY
			]),
		"mean_primary_total_variation_distance":
			mean([
				r["total_variation_distance"]
				for r in differences
				if r["decision_id"] in PRIMARY
			]),
		"differences_from_full_sample": differences
	}

# ============================================================
# 10. Smoothing sensitivity
# ============================================================

smoothing_results = {}

for smoothing in SMOOTHING_VALUES:

	rows = [
		estimate(did, samples, smoothing)
		for did in sorted(CAND)
	]

	smoothing_results[str(smoothing)] = {
		"smoothing_lambda": smoothing,
		"decision_results": rows,
		"primary_metrics": aggregate([
			r for r in rows
			if r["decision_id"] in PRIMARY
		])
	}

# ============================================================
# 11. Confidence and correctness diagnostics
# ============================================================

confidence_thresholds = {}

for threshold in [0.7, 0.8, 0.9]:

	selected = [
		r for r in primary_rows
		if r["confidence"] >= threshold
		and r["correct_prediction"] is not None
	]

	incorrect = [
		r for r in selected
		if r["correct_prediction"] is False
	]

	confidence_thresholds[str(threshold)] = {
		"threshold": threshold,
		"decision_count": len(selected),
		"incorrect_count": len(incorrect),
		"incorrect_decision_ids": [
			r["decision_id"]
			for r in incorrect
		],
		"accuracy": (
			1 - len(incorrect) / len(selected)
			if selected else None
		)
	}

stable_incorrect = []

for row in stability:

	did = row["decision_id"]

	if did not in PRIMARY:
		continue

	if not row["all_batches_same_unique_prediction"]:
		continue

	prediction = row["batch_predictions"][0]

	if prediction not in REF[did][
		"acceptable_alternatives"
	]:

		stable_incorrect.append({
			"decision_id": did,
			"prediction": prediction,
			"reference_alternative":
				REF[did]["acceptable_alternatives"][0],
			"full_sample_confidence":
				full_lookup[did]["confidence"],
			"full_sample_entropy":
				full_lookup[did]["entropy"],
			"batch_entropy_sd":
				row["batch_entropy_sd"]
		})

# ============================================================
# 12. Resource consumption
# ============================================================

resources = {
	"elapsed_seconds": summary([
		s["elapsed_seconds"]
		for s in samples
	]),
	"token_usage": {}
}

for key in [
	"prompt_tokens",
	"completion_tokens",
	"total_tokens"
]:

	values = [
		s["usage"][key]
		for s in samples
		if isinstance(
			s["usage"].get(key),
			(int, float)
		)
	]

	resources["token_usage"][key] = {
		**summary(values),
		"total": sum(values) if values else None
	}

# ============================================================
# 13. Consolidated empirical evidence
# ============================================================

results = {
	"project": "INTENT-AI",
	"experiment": "EP005",
	"campaign": "EP005_C002",
	"evaluation_dimension": "ED3",
	"analysis_version": "1.0.0",
	"created_at": datetime.now(
		timezone.utc
	).isoformat(),
	"evidence_class": "LIVE_EMPIRICAL",
	"evaluation_design":
		"FIXED_CANDIDATE_REPEATED_INTERPRETATION",
	"analysis_status": "COMPLETED_PILOT",
	"model": protocol["model"],
	"benchmark": protocol["benchmark"],
	"sample_count": len(samples),
	"decision_observations": len(samples) * 10,
	"primary_reference_decisions": len(PRIMARY),
	"delegated_reference_decisions": len(DELEGATED),
	"smoothing_lambda": LAMBDA,
	"verified_campaign_files": verified_files,
	"source_campaign_report_sha256": sha256(
		CAMPAIGN / "EP005_campaign_execution_report.json"
	),
	"source_campaign_manifest_sha256":
		sha256(manifest),
	"source_protocol_sha256":
		execution["protocol_sha256"],
	"source_schedule_sha256":
		execution["sampling_schedule_sha256"],
	"additional_provider_requests": 0,
	"original_experimental_outputs_modified": False,
	"reference_independently_revalidated": False,
	"candidate_discovery_evaluated": False,
	"stakeholder_probability_calibration_established": False,
	"analysis_decisions": {
		"ece_bins": ECE_EDGES,
		"ece_bins_frozen_before_sampling": False,
		"prediction_tie_policy":
			"STRICT_NO_UNIQUE_PREDICTION",
		"calibration_tie_policy":
			"EXCLUDE_AND_REPORT",
		"auroc_tie_policy":
			"EXCLUDE_PREDICTION_TIES_HALF_SCORE_ENTROPY_TIES",
		"confidence_thresholds": [0.7, 0.8, 0.9],
		"unknown_category":
			"UNLISTED_OR_INDETERMINATE_INTERPRETATION",
		"sample_size_analysis":
			"NESTED_PREFIXES_NOT_INDEPENDENT",
		"batch_analysis":
			"NON_OVERLAPPING_GROUPS_NOT_INDEPENDENT_CAMPAIGNS",
		"temperature_sensitivity_evaluated": False,
		"model_sensitivity_evaluated": False,
		"statistical_inference_performed": False
	},
	"primary_results": primary_results,
	"delegation_results": delegation_results,
	"decision_results": decision_results,
	"scope_sensitivity_exclusions": SCOPE_EXCLUSIONS,
	"scope_sensitivity_results": scope_sensitivity,
	"batch_results": batch_results,
	"stability_results": stability,
	"stability_summary": stability_summary,
	"sample_size_sensitivity": sample_size_results,
	"smoothing_sensitivity": smoothing_results,
	"confidence_threshold_diagnostics":
		confidence_thresholds,
	"stable_incorrect_predictions": stable_incorrect,
	"resource_consumption": resources
}

# ============================================================
# 14. Preserve reproducible analysis artefacts
# ============================================================

OUTPUT.mkdir(parents=True, exist_ok=False)

save(
	OUTPUT / "EP005_ED3_final_results.json",
	results
)

save(
	OUTPUT / "EP005_ED3_observations.json",
	samples
)

save(
	OUTPUT / "EP005_ED3_decision_metrics.json",
	decision_results
)

save(
	OUTPUT / "EP005_ED3_stability.json",
	stability
)

with (
	OUTPUT / "EP005_ED3_alternative_probabilities.csv"
).open("w", newline="", encoding="utf-8") as f:

	writer = csv.writer(f)

	writer.writerow([
		"decision_id",
		"description",
		"authority",
		"alternative",
		"reference_acceptable",
		"count",
		"empirical_frequency",
		"smoothed_probability",
		"entropy",
		"confidence"
	])

	for row in decision_results:

		for alternative in row["alternatives"]:

			writer.writerow([
				row["decision_id"],
				row["description"],
				row["authority"],
				alternative,
				alternative in row[
					"acceptable_alternatives"
				],
				row["counts"][alternative],
				row["empirical_frequencies"][alternative],
				row["probabilities"][alternative],
				row["entropy"],
				row["confidence"]
			])

with (
	OUTPUT / "EP005_ED3_observations.csv"
).open("w", newline="", encoding="utf-8") as f:

	writer = csv.writer(f)

	writer.writerow([
		"sample_id",
		"sample_index",
		"batch",
		"decision_id",
		"selected_alternative"
	])

	for sample in samples:

		for did, alternative in sorted(
			sample["interpretations"].items()
		):

			writer.writerow([
				sample["sample_id"],
				sample["sample_index"],
				sample["batch"],
				did,
				alternative
			])

# Preserve the analysis implementation itself.

(
	OUTPUT / "EP005_ED3_analysis_v1_0_0.py"
).write_bytes(
	Path(__file__).read_bytes()
)

(OUTPUT / "SHA256SUMS").write_text(
	"".join(
		f"{sha256(path)}  {path.name}\n"
		for path in sorted(OUTPUT.iterdir())
		if path.is_file()
		and path.name != "SHA256SUMS"
	),
	encoding="utf-8"
)

# ============================================================
# 15. Consolidated scientific output
# ============================================================

print("\n=== EP005.3 — ED3 ANALYSIS COMPLETED ===")

print("\nVerified campaign files:", verified_files)
print("Valid samples:", len(samples))
print("Decision observations:", len(samples) * 10)

print("\n=== PRIMARY RESULTS ===\n")

print(json.dumps(primary_results, indent=2))

print("\n=== DECISION-LEVEL RESULTS ===\n")

for row in decision_results:

	print(json.dumps({
		"decision_id": row["decision_id"],
		"description": row["description"],
		"authority": row["authority"],
		"counts": row["counts"],
		"probabilities": row["probabilities"],
		"entropy": row["entropy"],
		"conditional_substantive_entropy":
			row["conditional_substantive_entropy"],
		"confidence": row["confidence"],
		"prediction": row["predicted_alternative"],
		"reference": row["reference_alternative"],
		"correct": row["correct_prediction"],
		"brier_score": row["brier_score"]
	}, indent=2))

print("\n=== DELEGATION CONTROLS ===\n")

print(json.dumps(delegation_results, indent=2))

print("\n=== SCOPE SENSITIVITY ===\n")

print(json.dumps(scope_sensitivity, indent=2))

print("\n=== BATCH STABILITY ===\n")

print(json.dumps(stability_summary, indent=2))

for row in stability:
	print(json.dumps(row))

print("\n=== SAMPLE-SIZE SENSITIVITY ===\n")

for n, result in sample_size_results.items():

	metrics = result["primary_metrics"]

	print(json.dumps({
		"n": int(n),
		"mean_entropy": metrics["entropy"]["mean"],
		"dpa": metrics["dpa_strict"],
		"brier_score": metrics["brier_score"],
		"ece": metrics["calibration"]["ece"],
		"mean_entropy_difference_from_N30":
			result[
				"mean_primary_entropy_absolute_difference"
			],
		"mean_total_variation_distance_from_N30":
			result[
				"mean_primary_total_variation_distance"
			]
	}, indent=2))

print("\n=== SMOOTHING SENSITIVITY ===\n")

for smoothing, result in smoothing_results.items():

	metrics = result["primary_metrics"]

	print(json.dumps({
		"lambda": float(smoothing),
		"mean_entropy": metrics["entropy"]["mean"],
		"dpa": metrics["dpa_strict"],
		"brier_score": metrics["brier_score"],
		"ece": metrics["calibration"]["ece"],
		"auroc": metrics["discrimination"]["auroc"]
	}, indent=2))

print("\n=== CONFIDENCE DIAGNOSTICS ===\n")

print(json.dumps(
	confidence_thresholds,
	indent=2
))

print("\n=== STABLE INCORRECT PREDICTIONS ===\n")

print(json.dumps(stable_incorrect, indent=2))

print("\n=== RESOURCE CONSUMPTION ===\n")

print(json.dumps(resources, indent=2))

print("\n=== PRESERVED ANALYSIS ARTEFACTS ===\n")

for path in sorted(OUTPUT.iterdir()):
	print(path)

print("\nAdditional provider requests: 0")
print("Original experimental outputs modified: False")
print("EP005.3 STATUS: COMPLETED")

