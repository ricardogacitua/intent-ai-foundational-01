python3 - <<'PY'
import json
import hashlib
from pathlib import Path
from datetime import datetime, timezone

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"
BENCHMARK = EP003 / "benchmarks/B001/v3"

REVIEW = (
	BENCHMARK / "reference"
	/ "EP003_semantic_adjudication_v0.2.0.json"
)

CANDIDATE = (
	BENCHMARK / "reference"
	/ "EP003_gap_detection_reference_v0.1.0.json"
)

EVIDENCE = (
	EP003 / "analysis"
	/ "EP003_semantic_validation_evidence.json"
)

OUTPUT = (
	EP003 / "experimental_protocol"
	/ "EP003_semantic_reference_approval_v1.0.0.json"
)

EXPECTED_REVIEW_SHA = "5ebc1ea4e72a3573dea9a1d871768b0a1c6cfa0991812ca535b54b80a1edeb58"
EXPECTED_CANDIDATE_SHA = "383d22127e9feccdbf8e13099737387959a4d881881c6ee8bc17316cb97ed03b"
EXPECTED_EVIDENCE_SHA = "603b9fd437cc911545427416afd99f148d14a9385a4e4e6b923fa6a04d76e8ba"

EXPECTED_PUBLIC = {
	"initial_requirements.json": "ed4f230e1ff40dd641d36d22c577ba68de44a6f4d918700d74e9c773768b9109",
	"input_domain.json": "9d20f26549277193f18c5cbbcec0e0820538390be04764afae8f5ee2656126c3",
	"public_interface.json": "8863c749a7a0f18916f69feb2a3d9a917f46cd4c7b1a25ad22c3a2d4e54073e4"
}

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

# 1. Verify preserved evidence.

assert sha256(REVIEW) == EXPECTED_REVIEW_SHA
assert sha256(CANDIDATE) == EXPECTED_CANDIDATE_SHA
assert sha256(EVIDENCE) == EXPECTED_EVIDENCE_SHA

review = load(REVIEW)
candidate = load(CANDIDATE)
evidence = load(EVIDENCE)

assert review["review_version"] == "0.2.0"
assert review["status"] == "PENDING_RESEARCHER_APPROVAL"
assert review["reference_frozen"] is False
assert review["independent_validation"] is False

assert review["source_evidence_sha256"] == EXPECTED_EVIDENCE_SHA
assert review["candidate_reference_sha256"] == EXPECTED_CANDIDATE_SHA

# 2. Verify public experimental inputs.

public = BENCHMARK / "public"

actual_public = {
	str(p.relative_to(public)): sha256(p)
	for p in public.rglob("*")
	if p.is_file()
}

assert actual_public == EXPECTED_PUBLIC
assert review["public_input_checksums"] == EXPECTED_PUBLIC

# 3. Verify reference catalogue consistency.

original = review["reviewed_original_gaps"]
additional = review["additional_candidate_gaps"]

assert len(original) == 8
assert len(additional) == 5

original_ids = [g["id"] for g in original]
additional_ids = [g["id"] for g in additional]

assert original_ids == [
	f"G{i:03d}" for i in range(1, 9)
]

assert additional_ids == [
	f"G{i:03d}" for i in range(9, 14)
]

candidate_index = {
	g["id"]: g
	for g in candidate["reference_gaps"]
}

for gap in original:
	preserved = candidate_index[gap["id"]]

	for key, value in preserved.items():
		if key == "semantic_validation_status":
			continue

		assert gap[key] == value, (gap["id"], key)

assert sum(
	g["reference_consequence_weight"]
	for g in original
) == 74

assert all(
	g["reference_consequence_weight"] is None
	for g in additional
)

# 4. Verify all three evaluation configurations.

configs = review["reference_configurations"]

assert set(configs) == {"A", "A-S", "B"}

assert configs["A"]["gap_ids"] == original_ids
assert configs["A"]["gap_count"] == 8
assert configs["A"]["total_consequence_weight"] == 74

assert configs["A-S"]["gap_ids"] == [
	gid for gid in original_ids if gid != "G005"
]

assert configs["A-S"]["gap_count"] == 7
assert configs["A-S"]["total_consequence_weight"] == 66

assert configs["B"]["gap_ids"] == original_ids + additional_ids
assert configs["B"]["gap_count"] == 13
assert configs["B"]["total_consequence_weight"] is None

# 5. Verify delegated negative controls.

controls = {
	item["decision_id"]: item["delegation_evidence"]
	for item in review["negative_controls"]
}

assert controls == {
	"D009": "DEL001",
	"D010": "DEL002"
}

authority = {
	item["decision_id"]: item
	for item in evidence["source_artefacts"][
		"reference/reference_authority.json"
	]["content"]
}

for decision_id, delegation_id in controls.items():
	assert authority[decision_id]["authority"] == "delegated"
	assert (
		authority[decision_id]["public_delegation_evidence"]
		== delegation_id
	)

# 6. Record approved methodological decisions.

decisions = {
	"MD01": "Preserve the original eight reference gaps.",
	"MD02": "Retain the original synthetic consequence weight of 74.",
	"MD03": "Include a sensitivity analysis excluding G005.",
	"MD04": "Include five additional exploratory semantic gaps.",
	"MD05": "Use D009 and D010 as delegated negative controls.",
	"MD06": "Adjudicate legitimate out-of-reference detections separately using predefined rules.",
	"MD07": "Keep hidden reference information inaccessible to detection agents.",
	"MD08": "Document researcher-led AI-assisted review without claiming independent validation."
}

result = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.7.7",
	"evaluation_dimension": "ED2",
	"benchmark": "B001_v3",
	"approval_version": "1.0.0",
	"recorded_utc": datetime.now(timezone.utc).isoformat(),
	"status": "RESEARCHER_APPROVED_NOT_FROZEN",
	"approval": {
		"role": "principal_researcher",
		"method": "explicit_conversational_approval",
		"verbatim_response": "Approved",
		"approved_decisions": [
			{
				"id": key,
				"description": value,
				"status": "APPROVED"
			}
			for key, value in decisions.items()
		]
	},
	"source_checksums": {
		"semantic_adjudication": EXPECTED_REVIEW_SHA,
		"candidate_reference": EXPECTED_CANDIDATE_SHA,
		"semantic_validation_evidence": EXPECTED_EVIDENCE_SHA
	},
	"public_input_checksums": EXPECTED_PUBLIC,
	"reference_configurations": configs,
	"evaluation_metrics": {
		"A": ["GDP", "GDR", "GDF1", "CWGR"],
		"A-S": ["GDP", "GDR", "GDF1", "CWGR"],
		"B": ["GDP", "GDR", "GDF1"]
	},
	"negative_controls": review["negative_controls"],
	"independent_validation": False,
	"reference_frozen": False,
	"protocol_frozen": False,
	"campaign_authorised": False,
	"pending_requirements": [
		"Detection treatment implementation",
		"Semantic matching protocol",
		"Out-of-reference adjudication rules",
		"Undefined metric handling",
		"Infrastructure validation",
		"Reference and protocol freezing"
	],
	"limitations": review["limitations"]
}

# 7. Preserve approval without overwriting evidence.

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

if OUTPUT.exists():
	existing = load(OUTPUT)

	existing_comparison = {
		k: v for k, v in existing.items()
		if k != "recorded_utc"
	}

	expected_comparison = {
		k: v for k, v in result.items()
		if k != "recorded_utc"
	}

	assert existing_comparison == expected_comparison, (
		"Existing approval differs. No overwrite performed."
	)

	preservation_status = "EXISTING_RECORD_VERIFIED"

else:
	with OUTPUT.open("x", encoding="utf-8") as f:
		json.dump(result, f, indent=2, ensure_ascii=False)

	preservation_status = "NEW_RECORD_CREATED"

# 8. Report verification and approval.

print("=" * 60)
print("EP003.7.7 — RESEARCHER APPROVAL PRESERVED")
print("=" * 60)

print("Semantic adjudication checksum: VERIFIED")
print("Candidate reference checksum: VERIFIED")
print("Source evidence checksum: VERIFIED")
print("Public input checksums: VERIFIED")
print("Reference structural consistency: VERIFIED")
print("Delegated negative controls: VERIFIED")
print()

print("Approved methodological decisions:", len(decisions))
print()

for name, config in configs.items():
	print(
		f"Reference {name}: "
		f"{config['gap_count']} gaps; "
		f"weight={config['total_consequence_weight']}"
	)

print()
print("Preservation status:", preservation_status)
print("Researcher approval: APPROVED")
print("Independent validation: False")
print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print()
print("Output:", OUTPUT)
print("SHA-256:", sha256(OUTPUT))
print("Original EP002 files modified: 0")
print("Existing evidence overwritten: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY