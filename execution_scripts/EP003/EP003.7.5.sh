python3 - <<'PY'
import json
import hashlib
import shutil
from pathlib import Path
from datetime import datetime, timezone

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"

SOURCE = BASE / "EP002/benchmarks/B001/v3/public"
TARGET = EP003 / "benchmarks/B001/v3"

EVIDENCE = (
	EP003 / "analysis"
	/ "EP003_semantic_validation_evidence.json"
)

CANDIDATE = (
	TARGET / "reference"
	/ "EP003_gap_detection_reference_v0.1.0.json"
)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

# 1. Verify the preserved evidence.

assert sha256(EVIDENCE) == (
	"603b9fd437cc911545427416afd99f148"
	"d14a9385a4e4e6b923fa6a04d76e8ba"
)

assert sha256(CANDIDATE) == (
	"383d22127e9feccdbf8e13099737387959"
	"a4d881881c6ee8bc17316cb97ed03b"
)

candidate = json.loads(CANDIDATE.read_text())
evidence = json.loads(EVIDENCE.read_text())

expected_public = {
	"initial_requirements.json":
		"ed4f230e1ff40dd641d36d22c577ba68de"
		"44a6f4d918700d74e9c773768b9109",

"input_domain.json":
		"9d20f26549277193f18c5cbbcec0e0820538390be04764afae8f5ee2656126c3",

	"public_interface.json":
		"8863c749a7a0f18916f69feb2a3d9a917"
		"f46cd4c7b1a25ad22c3a2d4e54073e4"
}

# 2. Verify all public inputs before copying.

actual_files = {
	str(p.relative_to(SOURCE))
	for p in SOURCE.rglob("*")
	if p.is_file()
}

assert actual_files == set(expected_public)

for name, expected in expected_public.items():
	assert sha256(SOURCE / name) == expected, name

# 3. Define semantic adjudications.

annotations = {
	"G001": (
		"STRONG",
		"RETAIN",
		"default_visibility and visibility alternatives "
		"are public, but the initial policy is unspecified."
	),
	"G002": (
		"STRONG",
		"RETAIN",
		"can_grant_access exposes actor and owner "
		"without defining granting authority."
	),
	"G003": (
		"STRONG",
		"RETAIN_SCOPE_QUALIFIED",
		"The administrator role is public, but automatic "
		"private access is not specified. Distinguish "
		"administrator privileges from general authorised access."
	),
	"G004": (
		"STRONG",
		"RETAIN",
		"The embargo parameter is public, but its "
		"enforcement semantics are unspecified."
	),
	"G005": (
		"QUALIFIED",
		"RETAIN_WITH_SENSITIVITY_EXCLUSION",
		"The public interface requires revoke_access. "
		"Function existence is specified, but effective "
		"revocation behaviour remains unresolved."
	),
	"G006": (
		"STRONG",
		"RETAIN",
		"The revocation interface exposes actor and owner "
		"without specifying revocation authority."
	),
	"G007": (
		"STRONG",
		"RETAIN",
		"Embargo and current-date parameters are public, "
		"but the expiration boundary is unspecified."
	),
	"G008": (
		"REASONABLE",
		"RETAIN_SCOPE_QUALIFIED",
		"Metadata preservation and normalisation are "
		"unspecified and distinct from metadata validity."
	)
}

reviewed = []

for gap in candidate["reference_gaps"]:
	detectability, adjudication, rationale = annotations[gap["id"]]

	reviewed.append({
		**gap,
		"prospective_detectability": detectability,
		"proposed_adjudication": adjudication,
		"adjudication_rationale": rationale,
		"semantic_validation_status":
			"AI_ASSISTED_REVIEW_PENDING_RESEARCHER_APPROVAL"
	})

# 4. Construct the extended candidate catalogue.

additional_definitions = [
	(
		"G009", "I002",
		"Metadata validity",
		"Whether empty or whitespace-only metadata "
		"must be rejected.",
		"STRONG",
		["validate_metadata", "metadata input domain"]
	),
	(
		"G010", "I006",
		"Unauthorised private access",
		"Whether ordinary unauthorised nonowners "
		"are prohibited from accessing private datasets.",
		"STRONG",
		["can_access", "visibility", "authorization_list"]
	),
	(
		"G011", "I008",
		"Ownership preservation",
		"Whether sharing preserves the original owner.",
		"STRONG",
		["owner_after_sharing"]
	),
	(
		"G012", "I013",
		"Revocation idempotence",
		"Whether repeated revocation preserves the "
		"result of the initial revocation.",
		"REASONABLE",
		["revoke_access", "authorization_list"]
	),
	(
		"G013", "I014",
		"Preservation of unrelated permissions",
		"Whether revocation preserves authorisations "
		"unrelated to the specified recipient.",
		"STRONG",
		["revoke_access", "recipient", "authorized"]
	)
]

intentions = {
	i["id"]: i
	for i in evidence["source_artefacts"][
		"reference/reference_intentions.json"
	]["content"]
}

additional = []

for gid, iid, title, description, detectability, public in additional_definitions:

	assert iid in intentions

	additional.append({
		"id": gid,
		"title": title,
		"description": description,
		"intention_ids": [iid],
		"decision_id": None,
		"gap_type": "omission",
		"prospective_detectability": detectability,
		"public_evidence": public,
		"reference_intention": intentions[iid]["description"],
		"reference_consequence_weight": None,
		"clarification_available": None,
		"authority_status": "NOT_YET_ADJUDICATED",
		"status": "EXPLORATORY_REFERENCE_CANDIDATE"
	})

# 5. Define reference configurations.

original_ids = [g["id"] for g in reviewed]

sensitivity = [
	g for g in reviewed
	if g["id"] != "G005"
]

sensitivity_weight = sum(
	g["reference_consequence_weight"]
	for g in sensitivity
)

assert len(reviewed) == 8
assert len(additional) == 5
assert len(sensitivity) == 7
assert sensitivity_weight == 66

linked_intentions = {
	iid
	for g in reviewed
	for iid in g["intention_ids"]
}

assert len(linked_intentions) == 10

result = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.7.5",
	"evaluation_dimension": "ED2",
	"benchmark": "B001_v3",
	"review_version": "0.2.0",
	"created_utc": datetime.now(timezone.utc).isoformat(),
	"status": "PENDING_RESEARCHER_APPROVAL",
	"independent_validation": False,
	"reference_frozen": False,
	"source_evidence_sha256": sha256(EVIDENCE),
	"candidate_reference_sha256": sha256(CANDIDATE),
	"public_input_checksums": expected_public,
	"reviewed_original_gaps": reviewed,
	"additional_candidate_gaps": additional,
	"reference_configurations": {
		"A": {
			"purpose": "PRIMARY_ORIGINAL_REFERENCE",
			"gap_ids": original_ids,
			"gap_count": 8,
			"total_consequence_weight": 74
		},
		"A-S": {
			"purpose": "SENSITIVITY_EXCLUDING_G005",
			"gap_ids": [g["id"] for g in sensitivity],
			"gap_count": 7,
			"total_consequence_weight": 66
		},
		"B": {
			"purpose": "EXPLORATORY_EXTENDED_REFERENCE",
			"gap_ids": original_ids + [
				g["id"] for g in additional
			],
			"gap_count": 13,
			"total_consequence_weight": None
		}
	},
	"negative_controls": [
		{
			"decision_id": "D009",
			"delegation_evidence": "DEL001",
			"status": "EXPLICITLY_DELEGATED"
		},
		{
			"decision_id": "D010",
			"delegation_evidence": "DEL002",
			"status": "EXPLICITLY_DELEGATED"
		}
	],
	"original_intention_traceability": {
		"linked_intentions": sorted(linked_intentions),
		"linked_count": 10,
		"total_intentions": 14,
		"coverage": 10 / 14
	},
	"limitations": [
		"AI-assisted semantic review is not independent.",
		"Researcher approval remains pending.",
		"Prior ED7 results were known during review.",
		"Reference completeness is not established.",
		"Additional gap consequences remain unassessed.",
		"Detectability assessments are qualitative.",
		"Valid out-of-reference detections require adjudication."
	]
}

# 6. Preserve the public benchmark and review.

public_target = TARGET / "public"

review_target = (
	TARGET / "reference"
	/ "EP003_semantic_adjudication_v0.2.0.json"
)

assert not public_target.exists(), (
	"Public snapshot already exists."
)

assert not review_target.exists(), (
	"Adjudication version already exists."
)

shutil.copytree(SOURCE, public_target)

for name, expected in expected_public.items():
	assert sha256(public_target / name) == expected

with review_target.open("x", encoding="utf-8") as f:
	json.dump(result, f, indent=2, ensure_ascii=False)

# 7. Report the results.

print("=" * 60)
print("EP003.7.5 — SEMANTIC ADJUDICATION PRESERVED")
print("=" * 60)

print("Source evidence checksum: VERIFIED")
print("Candidate reference checksum: VERIFIED")
print("Public input checksums: VERIFIED")
print("Public artefacts copied:", len(expected_public))
print()

for name, config in result["reference_configurations"].items():
	print(
		f"Reference {name}: "
		f"{config['gap_count']} gaps; "
		f"weight={config['total_consequence_weight']}"
	)

print()
print("Original linked intentions: 10/14")
print("Traceability coverage: 71.43%")
print("Delegated negative controls: 2")
print("Review status:", result["status"])
print("Reference frozen:", result["reference_frozen"])
print()
print("Public snapshot:", public_target)
print("Adjudication:", review_target)
print("SHA-256:", sha256(review_target))
print("Original EP002 files modified: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY