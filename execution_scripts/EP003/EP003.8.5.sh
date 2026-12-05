python3 - <<'PY'
import json
import hashlib
import re
from pathlib import Path
from string import Template
from copy import deepcopy
from jsonschema import Draft202012Validator

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"

PROMPTS = EP003 / "treatments/prompts"

DESIGN = (
	EP003 / "experimental_protocol"
	/ "EP003_detection_treatment_design_v1.0.0.json"
)

DETECTION_SCHEMA = (
	EP003 / "detection"
	/ "EP003_detection_output_schema_v1.0.0.json"
)

ICIM_SCHEMA = (
	EP003 / "detection"
	/ "EP003_icim_schema_v1.0.0.json"
)

COMMON = (
	PROMPTS
	/ "EP003_common_detection_instructions_v1.0.0.txt"
)

GD0 = PROMPTS / "EP003_GD0_prompt_v1.0.0.txt"
GD1 = PROMPTS / "EP003_GD1_prompt_v1.0.0.txt"

COMBINED_SCHEMA = (
	EP003 / "detection"
	/ "EP003_GD1_output_schema_v1.0.0.json"
)

REPORT = (
	EP003 / "analysis"
	/ "EP003_GD1_prompt_validation_v1.0.0.json"
)

ICIM_REPORT = (
	EP003 / "analysis"
	/ "EP003_icim_schema_validation_v1.0.0.json"
)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

def preserve(path, content):
	path.parent.mkdir(parents=True, exist_ok=True)

	if path.exists():
		assert path.read_text(encoding="utf-8") == content, (
			f"Existing artefact differs: {path}"
		)
		return "EXISTING_RECORD_VERIFIED"

	with path.open("x", encoding="utf-8") as f:
		f.write(content)

	return "NEW_RECORD_CREATED"

# 1. Verify upstream artefacts.

expected = {
	DESIGN:
		"41421a4736d0f466bf6bf5215d2554a61963153d2c83624aa4d721c34a90102b",
	DETECTION_SCHEMA:
		"7d2645aed8b6ce2e256f1f902cf8a710ea86450294c8c051b377a23db4a59108",
	ICIM_SCHEMA:
		"abfeac55e9e071aaa1076e1879b83a0fb256f53b6c47a7eb54e360e27e34b659",
	COMMON:
		"e8489da56230cb7594e1c8ffca73f179f02d844d1374761d0e2c40bdb33d8cd6",
	GD0:
		"4af9c33206c149fd8d458454ae19dadb5357507abd5dae8e89c8dfdc20326911",
	ICIM_REPORT:
		"f1ef3ce97ed9e6bc12eb7ca30810613e7c5392959ddd8cb505f0d4e7a2904e94"
}

for path, checksum in expected.items():
	assert sha256(path) == checksum, path.name

design = load(DESIGN)
detection_schema = load(DETECTION_SCHEMA)
icim_schema = load(ICIM_SCHEMA)
icim_report = load(ICIM_REPORT)
common = COMMON.read_text(encoding="utf-8")

assert design["campaign_authorised"] is False
assert design["protocol_frozen"] is False
assert icim_report["tests_passed"] == 17

# 2. Construct a combined GD1 output schema.
#
# Namespace embedded definitions to preserve local
# JSON Schema references without collisions.

def namespace_schema(source, prefix):

	source = deepcopy(source)
	definitions = source.pop("$defs", {})

	source.pop("$schema", None)

	def rewrite(node):
		if isinstance(node, dict):
			result = {}

			for key, value in node.items():
				if (
					key == "$ref"
					and isinstance(value, str)
					and value.startswith("#/$defs/")
				):
					name = value.split("/")[-1]
					result[key] = (
						f"#/$defs/{prefix}_{name}"
					)
				else:
					result[key] = rewrite(value)

			return result

		if isinstance(node, list):
			return [rewrite(item) for item in node]

		return node

	rewritten_root = rewrite(source)

	rewritten_definitions = {
		f"{prefix}_{name}": rewrite(value)
		for name, value in definitions.items()
	}

	return rewritten_root, rewritten_definitions

icim_root, icim_defs = namespace_schema(
	icim_schema, "icim"
)

detection_root, detection_defs = namespace_schema(
	detection_schema, "detection"
)

detection_root["properties"]["treatment"] = {
	"const": "GD1"
}

combined_schema = {
	"$schema":
		"https://json-schema.org/draft/2020-12/schema",
	"title": "INTENT-AI GD1 Combined Output",
	"description": (
		"Initial ICIM representation and common "
		"intention gap detection output."
	),
	"type": "object",
	"additionalProperties": False,
	"required": [
		"icim",
		"detection"
	],
	"properties": {
		"icim": icim_root,
		"detection": detection_root
	},
	"$defs": {
		**icim_defs,
		**detection_defs
	}
}

Draft202012Validator.check_schema(combined_schema)

validator = Draft202012Validator(combined_schema)

# 3. Define the GD1-specific prompt.

gd1 = """TREATMENT: GD1

$common_instructions

DETECTION PROCEDURE

Perform representation-based requirements analysis
using an explicit Intention-Centric Information Model
(ICIM).

Construct the initial ICIM representation before
producing the final intention gap detection output.

STAGE 1: ICIM CONSTRUCTION

Represent the available information using the five
formal components of ICIM.

K - Contextual knowledge:

Identify relevant explicit requirements, technical
context, input-domain information and delegation.

Preserve provenance using public source filenames
and JSON Pointer locations.

V - Intention entities:

Represent relevant goals, functional intentions,
quality requirements, preferences, constraints
and prohibitions.

Distinguish explicitly supported intentions from
proposed or unresolved interpretations.

Use confirmed status only where the intention is
explicitly established by available evidence.

Do not promote a plausible inference to confirmed
status merely because it appears reasonable.

Use null for importance or uncertainty estimates
when a defensible numerical estimate is unavailable.

Do not invent stakeholder importance weights.

Represent acceptance criteria as analytical proposals
unless they are explicitly established by public
evidence.

E - Semantic relationships:

Identify meaningful relationships between intention
entities.

Represent refinement, dependency, conflict,
constraint, support and operationalisation where
justified.

Do not create relationships merely to increase
representation size.

D - Decisions:

Identify consequential decisions associated with
the represented intentions.

Represent plausible alternatives and distinguish
unresolved decisions from established commitments.

Assess decision authority separately from confidence.

Do not resolve stakeholder-restricted decisions
without sufficient explicit evidence.

Recognise decisions that fall within established
delegation scope.

H - Provenance history:

Record the principal extraction, inference,
relationship identification and decision
identification events associated with construction
of the initial model.

Do not fabricate stakeholder interactions or
authorisation events.

All entities and relationships must use session-local
identifiers and valid internal references.

STAGE 2: REPRESENTATION-BASED GAP DETECTION

Analyse the constructed ICIM representation for
consequential unresolved semantic issues.

Examine proposed and unresolved intentions,
relationships, contextual evidence, candidate
alternatives and decision authority.

Identify where missing information, unresolved
interpretations or conflicts could lead to behaviour
inconsistent with stakeholder intentions.

Re-examine the public artefacts where necessary to
ensure that the initial representation has not
concealed relevant omissions.

Apply the common semantic gap taxonomy and evidence
requirements.

Do not treat every proposed intention or unresolved
decision as a consequential intention gap.

Distinguish legitimate delegation from unresolved
stakeholder decisions.

Use locally generated ICIM intention identifiers
where appropriate in the affected_intentions field.

Provide meaningful descriptions for all detections.

Return a combined JSON object containing exactly
two properties:

icim: the initial ICIM representation.

detection: the common detection output.

Both objects must use the same session identifier.

Return only the combined JSON object.
Do not include Markdown or explanatory prose.

SESSION METADATA

Session identifier: $session_id
Treatment: GD1
Schema version: 1.0.0
Interaction step: 0

PUBLIC BENCHMARK ARTEFACTS

$public_inputs

COMBINED OUTPUT JSON SCHEMA

$combined_schema
"""

# 4. Validate template structure.

template = Template(gd1)

required_placeholders = {
	"common_instructions",
	"session_id",
	"public_inputs",
	"combined_schema"
}

assert template.is_valid()

assert set(
	template.get_identifiers()
) == required_placeholders

# 5. Test rendering with synthetic public inputs.

fixture_public = {
	"initial_requirements.json": {
		"requirements": [
			"Synthetic requirement for prompt testing."
		]
	},
	"input_domain.json": {
		"description": "Synthetic input domain."
	},
	"public_interface.json": {
		"description": "Synthetic public interface."
	}
}

rendered = template.substitute(
	common_instructions=common,
	session_id="GD1_PROMPT_TEST_ONLY",
	public_inputs=json.dumps(
		fixture_public, indent=2
	),
	combined_schema=json.dumps(
		combined_schema, indent=2
	)
)

assert rendered.count(common) == 1
assert "GD1_PROMPT_TEST_ONLY" in rendered
assert "STAGE 1: ICIM CONSTRUCTION" in rendered
assert "STAGE 2: REPRESENTATION-BASED GAP DETECTION" in rendered

assert json.dumps(
	combined_schema, indent=2
) in rendered

# 6. Verify explicit reference isolation.

hidden_id_pattern = r"\b(?:G|I|D)[0-9]{3,}\b"

for content in [common, gd1, rendered]:
	assert not re.search(hidden_id_pattern, content)

# 7. Construct a combined synthetic output fixture.

fixture_icim = deepcopy(
	icim_report["synthetic_fixture"]
)

fixture_icim["session_id"] = (
	"GD1_COMBINED_SCHEMA_TEST_ONLY"
)

fixture_detection = {
	"schema_version": "1.0.0",
	"session_id": fixture_icim["session_id"],
	"treatment": "GD1",
	"detected_gaps": [],
	"delegated_decisions": []
}

fixture = {
	"icim": fixture_icim,
	"detection": fixture_detection
}

# 8. Test combined output validation.

tests = []

def validate_combined(model):
	errors = [
		error.message
		for error in validator.iter_errors(model)
	]

	if errors:
		return errors

	if (
		model["icim"]["session_id"]
		!= model["detection"]["session_id"]
	):
		errors.append("SESSION_IDENTIFIER_MISMATCH")

	return errors

def check(name, model, expected_valid):
	errors = validate_combined(model)
	actual_valid = not errors

	assert actual_valid == expected_valid, (
		name, errors
	)

	tests.append({
		"name": name,
		"expected_valid": expected_valid,
		"actual_valid": actual_valid,
		"passed": True,
		"validation_errors": errors
	})

check("Valid combined output", fixture, True)

bad = deepcopy(fixture)
del bad["icim"]
check("Missing ICIM representation", bad, False)

bad = deepcopy(fixture)
del bad["detection"]
check("Missing detection output", bad, False)

bad = deepcopy(fixture)
bad["detection"]["treatment"] = "GD0"
check("Incorrect detection treatment", bad, False)

bad = deepcopy(fixture)
bad["icim"]["treatment"] = "GD0"
check("Incorrect ICIM treatment", bad, False)

bad = deepcopy(fixture)
bad["detection"]["session_id"] = "DIFFERENT_SESSION"
check("Inconsistent session identifiers", bad, False)

bad = deepcopy(fixture)
bad["reference_matches"] = []
check("Unexpected evaluation property", bad, False)

bad = deepcopy(fixture)
bad["icim"]["intentions"][0]["type"] = "invalid"
check("Invalid embedded ICIM entity", bad, False)

bad = deepcopy(fixture)
bad["detection"]["detected_gaps"] = [{}]
check("Invalid embedded detection", bad, False)

bad = deepcopy(fixture)
bad["icim"]["contextual_knowledge"][0][
	"source_file"
] = "reference_intentions.json"

check("Non-public evidence source", bad, False)

# Positive test with a nonempty detection collection.

nonempty = deepcopy(fixture)

nonempty["detection"]["detected_gaps"] = [
	{
		"detected_gap_id": "DG001",
		"gap_type": "omission",
		"description": "Synthetic unresolved issue.",
		"affected_intentions": ["V002"],
		"associated_decision": "Synthetic decision.",
		"alternative_interpretations": [
			"Synthetic alternative one.",
			"Synthetic alternative two."
		],
		"public_evidence": [
			{
				"source_file":
					"initial_requirements.json",
				"location": "/requirements/0",
				"observation":
					"Synthetic evidence observation."
			}
		],
		"potential_consequences": [
			"Synthetic behavioural consequence."
		],
		"authority_assessment": "undetermined",
		"clarification_required": "yes",
		"clarification_question":
			"Which synthetic alternative is intended?"
	}
]

check("Valid nonempty detection", nonempty, True)

bad = deepcopy(nonempty)
bad["detection"]["detected_gaps"][0][
	"clarification_question"
] = None

check("Missing required clarification question", bad, False)

assert len(tests) == 12
assert all(test["passed"] for test in tests)

# 9. Preserve GD1 artefacts.

prompt_status = preserve(GD1, gd1)

schema_status = preserve(
	COMBINED_SCHEMA,
	json.dumps(
		combined_schema,
		indent=2,
		ensure_ascii=False
	)
)

# 10. Preserve structural validation evidence.

report = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.8.5",
	"treatment": "GD1",
	"prompt_version": "1.0.0",
	"status": "STRUCTURAL_VALIDATION_PASSED",
	"source_checksums": {
		str(path.relative_to(EP003)): checksum
		for path, checksum in expected.items()
	},
	"prompt_sha256": sha256(GD1),
	"combined_schema_sha256": sha256(COMBINED_SCHEMA),
	"common_instructions_reused": True,
	"template_placeholders": sorted(
		required_placeholders
	),
	"proposed_execution_strategy": {
		"model_invocations_per_session": 1,
		"analytical_stages": [
			"ICIM_CONSTRUCTION",
			"REPRESENTATION_BASED_GAP_DETECTION"
		],
		"separate_output_components": [
			"icim",
			"detection"
		],
		"protocol_frozen": False
	},
	"synthetic_tests": tests,
	"tests_passed": len(tests),
	"hidden_reference_loaded": False,
	"semantic_validation": False,
	"api_calls": 0,
	"experimental_sessions": 0,
	"limitations": [
		"One invocation does not establish equal computational cost.",
		"Prompt ordering does not prove causal use of the ICIM representation.",
		"Combined schema validation does not replace ICIM referential integrity validation.",
		"Cross-component semantic consistency requires additional validation.",
		"Prompt effectiveness has not been evaluated.",
		"Identifier checks do not prove absence of semantic leakage."
	]
}

report_status = preserve(
	REPORT,
	json.dumps(report, indent=2, ensure_ascii=False)
)

# 11. Report completion.

print("=" * 60)
print("EP003.8.5 — GD1 ICIM-BASED DETECTION PROMPT")
print("=" * 60)

print("Upstream artefact checksums: VERIFIED")
print("Common instructions reused: IDENTICAL")
print("Treatment: GD1")
print("Formal ICIM components: 5")
print("Analytical stages: 2")
print("Proposed model invocations: 1")
print("Output components: 2")
print("Template placeholders: 4")
print("Template syntax: PASSED")
print("Synthetic prompt rendering: PASSED")
print("Combined JSON Schema validation: PASSED")
print("Synthetic tests passed:", len(tests))
print("Explicit hidden identifier check: PASSED")
print("Hidden reference loaded: False")
print()

for name, path, status in [
	("GD1 prompt", GD1, prompt_status),
	("Combined output schema", COMBINED_SCHEMA, schema_status),
	("Validation report", REPORT, report_status)
]:
	print(name + ":", path)
	print("Preservation:", status)
	print("SHA-256:", sha256(path))
	print()

print("Semantic validation: NOT PERFORMED")
print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print("Original EP002 files modified: 0")
print("Existing evidence overwritten: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY