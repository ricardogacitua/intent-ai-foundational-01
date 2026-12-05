python3 - <<'PY'
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

BASE = Path.home() / "intent-ai-experiments"

SOURCE = BASE / "EP002/benchmarks/B001/v3"

CANDIDATE = (
	BASE / "EP003/benchmarks/B001/v3/reference"
	/ "EP003_gap_detection_reference_v0.1.0.json"
)

TARGET = (
	BASE / "EP003/analysis"
	/ "EP003_semantic_validation_evidence.json"
)

EXPECTED_SHA = (
	"383d22127e9feccdbf8e13099737387959"
	"a4d881881c6ee8bc17316cb97ed03b"
)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

# 1. Verify the candidate reference.

assert CANDIDATE.is_file()
assert sha256(CANDIDATE) == EXPECTED_SHA

candidate = json.loads(CANDIDATE.read_text())

assert candidate["reference_gap_count"] == 8
assert candidate["total_reference_consequence_weight"] == 74
assert candidate["status"] == "CANDIDATE_NOT_FROZEN"

# 2. Collect semantic evidence from the original benchmark.

keywords = (
	"requirement",
	"intention",
	"decision",
	"authority",
	"delegation",
	"gap",
	"consequence"
)

artefacts = {}

for path in sorted(SOURCE.rglob("*.json")):

	relative = str(path.relative_to(SOURCE))

	if not any(k in path.name.lower() for k in keywords):
		continue

	artefacts[relative] = {
		"sha256": sha256(path),
		"content": json.loads(path.read_text())
	}

assert artefacts, "No semantic evidence found."

# 3. Verify original catalogue provenance.

original_checksums = candidate[
	"source"
]["original_catalogue_checksums"]

for relative, expected in original_checksums.items():

	original = SOURCE / relative

	assert original.is_file(), relative
	assert sha256(original) == expected, relative

# 4. Prepare the semantic review package.

result = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.7.1",
	"evaluation_dimension": "ED2",
	"benchmark": "B001_v3",
	"created_utc": datetime.now(
		timezone.utc
	).isoformat(),
	"status": "PENDING_SEMANTIC_REVIEW",
	"candidate_reference_sha256": sha256(CANDIDATE),
	"candidate_reference": candidate,
	"source_artefact_count": len(artefacts),
	"source_artefacts": artefacts,
	"review_criteria": [
		"Consistency with initial requirements",
		"Correctness of associated intention identifiers",
		"Correctness of associated decision identifiers",
		"Appropriateness of gap classification",
		"Prospective detectability",
		"Consistency with decision authority",
		"Consistency of consequence weights",
		"Potential missing reference gaps",
		"Distinction from delegated decisions"
	],
	"independent_validation": False,
	"reference_frozen": False
}

TARGET.parent.mkdir(parents=True, exist_ok=True)

with TARGET.open("x", encoding="utf-8") as f:
	json.dump(result, f, indent=2, ensure_ascii=False)

# 5. Report the evidence package.

print("=" * 60)
print("EP003.7.1 — SEMANTIC VALIDATION EVIDENCE")
print("=" * 60)

print("Candidate reference checksum: VERIFIED")
print("Original catalogue checksums: VERIFIED")
print()

print("Collected semantic artefacts:")

for relative in artefacts:
	print(" -", relative)

print()
print("Artefacts collected:", len(artefacts))
print("Candidate gaps:", candidate["reference_gap_count"])
print("Total consequence weight:", 74)
print("Output:", TARGET)
print("Size:", TARGET.stat().st_size, "bytes")
print("SHA-256:", sha256(TARGET))
print("Semantic validation: PENDING")
print("Original EP002 files modified: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY