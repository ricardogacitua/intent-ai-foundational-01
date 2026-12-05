python3 - <<'PY'
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

BASE = Path.home() / "intent-ai-experiments"

SOURCE = BASE / "EP003/analysis/EP003_reference_catalogues.json"

OUTPUT = BASE / "EP003/benchmarks/B001/v3/reference"

raw = SOURCE.read_bytes()
source = json.loads(raw)
catalogues = source["catalogues"]

gaps = catalogues[
	"reference/reference_gaps.json"
]["content"]

consequence_catalogue = catalogues[
	"reference/reference_consequences.json"
]["content"]

consequences = consequence_catalogue["consequences"]

dimensions = consequence_catalogue["dimensions"]
minimum, maximum = consequence_catalogue["dimension_range"]

# 1. Validate structural consistency.

assert len(gaps) == 8
assert len(consequences) == 22
assert len({g["id"] for g in gaps}) == len(gaps)
assert consequence_catalogue["aggregation"] == "sum"

decision_index = {}

for record in consequences:

	assert all(
		minimum <= record[d] <= maximum
		for d in dimensions
	)

	assert record["total_loss"] == sum(
		record[d] for d in dimensions
	)

	decision_index.setdefault(
		record["decision_id"], []
	).append(record)

assert len(decision_index) == 10

# 2. Construct the candidate evaluation reference.

reference_gaps = []

for gap in gaps:

	decision_id = gap["decision_id"]
	alternatives = decision_index[decision_id]

	weight = max(
		record["total_loss"]
		for record in alternatives
	)

	reference_gaps.append({
		**gap,
		"reference_consequence_weight": weight,
		"consequence_weight_method":
			"MAXIMUM_ALTERNATIVE_TOTAL_LOSS",
		"consequence_assessment_type":
			"SYNTHETIC_REFERENCE",
		"consequence_alternatives": alternatives,
		"semantic_validation_status":
			"PENDING_REVIEW"
	})

total_weight = sum(
	g["reference_consequence_weight"]
	for g in reference_gaps
)

assert total_weight == 74

gap_decisions = {
	g["decision_id"] for g in reference_gaps
}

non_gap_decisions = [
	{
		"decision_id": decision_id,
		"alternatives": alternatives,
		"validation_status": "PENDING_REVIEW"
	}
	for decision_id, alternatives
	in sorted(decision_index.items())
	if decision_id not in gap_decisions
]

# 3. Establish provenance and evaluation metadata.

result = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"evaluation_dimension": "ED2",
	"benchmark": "B001_v3",
	"reference_version": "0.1.0",
	"created_utc": datetime.now(
		timezone.utc
	).isoformat(),
	"status": "CANDIDATE_NOT_FROZEN",
	"source": {
		"file": SOURCE.name,
		"sha256": hashlib.sha256(raw).hexdigest(),
		"original_catalogue_checksums": {
			name: item["sha256"]
			for name, item in catalogues.items()
		}
	},
	"evaluation_metrics": [
		"GDP",
		"GDR",
		"GDF1",
		"CWGR"
	],
	"consequence_weight_method":
		"MAXIMUM_ALTERNATIVE_TOTAL_LOSS",
	"reference_gap_count": len(reference_gaps),
	"total_reference_consequence_weight": total_weight,
	"reference_gaps": reference_gaps,
	"non_gap_decision_candidates": non_gap_decisions,
	"limitations": [
		"Reference gaps remain candidates.",
		"Only omission gaps are represented.",
		"Consequence weights are synthetic.",
		"G008 normalisation must be distinguished "
		"from metadata validity.",
		"Reference completeness is not established.",
		"Semantic validation remains pending."
	]
}

# 4. Preserve the versioned reference artefact.

OUTPUT.mkdir(parents=True, exist_ok=True)

target = OUTPUT / "EP003_gap_detection_reference_v0.1.0.json"

with target.open("x", encoding="utf-8") as f:
	json.dump(result, f, indent=2, ensure_ascii=False)

checksum = hashlib.sha256(
	target.read_bytes()
).hexdigest()

# 5. Report results.

print("=" * 60)
print("EP003.6 — CANDIDATE REFERENCE CREATED")
print("=" * 60)

print(f"{'Gap':<8}{'Decision':<12}{'Weight':>8}")
print("-" * 30)

for gap in reference_gaps:
	print(
		f"{gap['id']:<8}"
		f"{gap['decision_id']:<12}"
		f"{gap['reference_consequence_weight']:>8}"
	)

print("-" * 30)
print(f"{'Total':<20}{total_weight:>8}")

print()
print("Reference gaps:", len(reference_gaps))
print("Consequence records:", len(consequences))
print("Non-gap decision candidates:", len(non_gap_decisions))
print("Reference status:", result["status"])
print("Output:", target)
print("SHA-256:", checksum)
print("Original EP002 files modified: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY