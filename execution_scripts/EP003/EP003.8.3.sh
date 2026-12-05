python3 - <<'PY'
import json
import hashlib
import importlib.util
from pathlib import Path
from copy import deepcopy

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"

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

VALIDATOR = (
	EP003 / "detection"
	/ "validate_icim_v1_0_0.py"
)

TEST_REPORT = (
	EP003 / "analysis"
	/ "EP003_icim_schema_validation_v1.0.0.json"
)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def preserve_text(path, content):
	path.parent.mkdir(parents=True, exist_ok=True)

	if path.exists():
		assert path.read_text(encoding="utf-8") == content, (
			f"Existing artefact differs: {path}"
		)
		return "EXISTING_RECORD_VERIFIED"

	with path.open("x", encoding="utf-8") as f:
		f.write(content)

	return "NEW_RECORD_CREATED"

def preserve_json(path, content):
	return preserve_text(
		path,
		json.dumps(content, indent=2, ensure_ascii=False)
	)

# 1. Verify approved upstream artefacts.

assert sha256(DESIGN) == "41421a4736d0f466bf6bf5215d2554a61963153d2c83624aa4d721c34a90102b"

assert sha256(DETECTION_SCHEMA) == "7d2645aed8b6ce2e256f1f902cf8a710ea86450294c8c051b377a23db4a59108"

design = json.loads(DESIGN.read_text())

assert design["status"] == "RESEARCHER_APPROVED_NOT_FROZEN"
assert design["campaign_authorised"] is False
assert design["treatments"]["GD1"][
	"explicit_intention_representation"
] is True

# 2. Define reusable schema components.

text = {
	"type": "string",
	"minLength": 1,
	"pattern": "\\S"
}

def identifier(prefix):
	return {
		"type": "string",
		"pattern": f"^{prefix}[0-9]{{3,}}$"
	}

def array(items, minimum=0):
	return {
		"type": "array",
		"items": items,
		"minItems": minimum,
		"uniqueItems": True
	}

def obj(properties):
	return {
		"type": "object",
		"additionalProperties": False,
		"required": list(properties),
		"properties": properties
	}

def ref(name):
	return {"$ref": f"#/$defs/{name}"}

authority = {
	"enum": [
		"stakeholder",
		"shared",
		"delegated",
		"undetermined"
	]
}

nullable_estimate = {
	"anyOf": [
		{
			"type": "number",
			"minimum": 0,
			"maximum": 1
		},
		{"type": "null"}
	]
}

# 3. K — Contextual knowledge and supporting evidence.

context_schema = obj({
	"id": identifier("K"),
	"source_file": {
		"enum": [
			"initial_requirements.json",
			"input_domain.json",
			"public_interface.json"
		]
	},
	"location": text,
	"description": text,
	"evidence_type": {
		"enum": [
			"explicit_requirement",
			"technical_context",
			"delegation",
			"input_domain"
		]
	}
})

# 4. V — Intention-related knowledge entities.

intention_schema = obj({
	"id": identifier("V"),
	"type": {
		"enum": [
			"goal",
			"functional",
			"quality",
			"preference",
			"constraint",
			"prohibition"
		]
	},
	"description": text,
	"importance": nullable_estimate,
	"status": {
		"enum": [
			"proposed",
			"confirmed",
			"rejected",
			"unresolved"
		]
	},
	"uncertainty": nullable_estimate,
	"authority": authority,
	"evidence_ids": array(identifier("K")),
	"acceptance_criteria": array(text)
})

# 5. E — Typed semantic relationships.

relationship_schema = obj({
	"id": identifier("E"),
	"source_id": identifier("V"),
	"target_id": identifier("V"),
	"type": {
		"enum": [
			"refines",
			"dependsOn",
			"conflictsWith",
			"constrains",
			"supports",
			"operationalizes"
		]
	},
	"rationale": text,
	"evidence_ids": array(identifier("K"))
})

# 6. D — Decisions and candidate alternatives.

alternative_schema = obj({
	"id": identifier("A"),
	"description": text
})

decision_schema = obj({
	"id": identifier("CD"),
	"description": text,
	"affected_intention_ids": array(identifier("V")),
	"alternatives": array(ref("alternative"), 1),
	"authority": authority,
	"status": {
		"enum": [
			"unresolved",
			"proposed",
			"deferred",
			"resolved"
		]
	},
	"selected_alternative_id": {
		"anyOf": [
			identifier("A"),
			{"type": "null"}
		]
	},
	"evidence_ids": array(identifier("K")),
	"rationale": text
})

# 7. H — Provenance history.

history_schema = obj({
	"id": identifier("H"),
	"interaction_step": {"const": 0},
	"event_type": {
		"enum": [
			"extraction",
			"inference",
			"relationship_identification",
			"decision_identification",
			"model_initialisation"
		]
	},
	"affected_entity_ids": array({
		"type": "string",
		"pattern": "^(V|E|K|CD)[0-9]{3,}$"
	}),
	"evidence_ids": array(identifier("K")),
	"description": text
})

# 8. Assemble the complete ICIM schema.

schema = {
	"$schema": "https://json-schema.org/draft/2020-12/schema",
	"title": "INTENT-AI ICIM Initial Representation",
	"description": (
		"Initial intention representation at interaction "
		"step zero, before stakeholder clarification."
	),
	**obj({
		"schema_version": {"const": "1.0.0"},
		"session_id": text,
		"treatment": {"const": "GD1"},
		"interaction_step": {"const": 0},
		"intentions": array(ref("intention")),
		"relationships": array(ref("relationship")),
		"contextual_knowledge": array(ref("context")),
		"decisions": array(ref("decision")),
		"history": array(ref("history"))
	}),
	"$defs": {
		"intention": intention_schema,
		"relationship": relationship_schema,
		"context": context_schema,
		"alternative": alternative_schema,
		"decision": decision_schema,
		"history": history_schema
	}
}

assert len(intention_schema["properties"]) == 9

from jsonschema import Draft202012Validator

Draft202012Validator.check_schema(schema)

# 9. Implement complementary structural validation.

validator_source = '''import json
from pathlib import Path
from jsonschema import Draft202012Validator

SCHEMA_PATH = (
	Path(__file__).parent
	/ "EP003_icim_schema_v1.0.0.json"
)

def validate_icim(model):
	schema = json.loads(
		SCHEMA_PATH.read_text(encoding="utf-8")
	)

	validator = Draft202012Validator(schema)

	errors = [
		f"SCHEMA: {error.json_path}: {error.message}"
		for error in validator.iter_errors(model)
	]

	if errors:
		return errors

	collections = [
		"intentions",
		"relationships",
		"contextual_knowledge",
		"decisions",
		"history"
	]

	indexes = {}

	for name in collections:
		records = model[name]
		ids = [record["id"] for record in records]

		if len(ids) != len(set(ids)):
			errors.append(
				f"DUPLICATE_IDENTIFIER: {name}"
			)

		indexes[name] = {
			record["id"]: record for record in records
		}

	intentions = indexes["intentions"]
	context = indexes["contextual_knowledge"]

	all_entities = set()

	for name in collections:
		if name != "history":
			all_entities.update(indexes[name])

	for name in [
		"intentions",
		"relationships",
		"decisions",
		"history"
	]:
		for record in model[name]:
			for evidence_id in record["evidence_ids"]:
				if evidence_id not in context:
					errors.append(
						f"UNKNOWN_EVIDENCE: "
						f"{record['id']} -> {evidence_id}"
					)

	for intention in model["intentions"]:
		if intention["status"] == "confirmed":
			if not intention["evidence_ids"]:
				errors.append(
					f"CONFIRMED_WITHOUT_EVIDENCE: "
					f"{intention['id']}"
				)

	for edge in model["relationships"]:
		for endpoint in ["source_id", "target_id"]:
			if edge[endpoint] not in intentions:
				errors.append(
					f"UNKNOWN_RELATIONSHIP_ENDPOINT: "
					f"{edge['id']} -> {edge[endpoint]}"
				)

	for decision in model["decisions"]:
		for intention_id in decision["affected_intention_ids"]:
			if intention_id not in intentions:
				errors.append(
					f"UNKNOWN_DECISION_INTENTION: "
					f"{decision['id']} -> {intention_id}"
				)

		alternatives = [
			item["id"]
			for item in decision["alternatives"]
		]

		if len(alternatives) != len(set(alternatives)):
			errors.append(
				f"DUPLICATE_ALTERNATIVE: {decision['id']}"
			)

		selected = decision["selected_alternative_id"]

		if selected is not None and selected not in alternatives:
			errors.append(
				f"UNKNOWN_SELECTED_ALTERNATIVE: "
				f"{decision['id']}"
			)

		if decision["status"] == "resolved":
			if selected is None:
				errors.append(
					f"RESOLVED_WITHOUT_SELECTION: "
					f"{decision['id']}"
				)

			if decision["authority"] == "undetermined":
				errors.append(
					f"RESOLVED_WITH_UNDETERMINED_AUTHORITY: "
					f"{decision['id']}"
				)

			if not decision["evidence_ids"]:
				errors.append(
					f"RESOLVED_WITHOUT_EVIDENCE: "
					f"{decision['id']}"
				)

		elif selected is not None:
			errors.append(
				f"UNRESOLVED_WITH_SELECTION: "
				f"{decision['id']}"
			)

	for event in model["history"]:
		for entity_id in event["affected_entity_ids"]:
			if entity_id not in all_entities:
				errors.append(
					f"UNKNOWN_HISTORY_ENTITY: "
					f"{event['id']} -> {entity_id}"
				)

	return errors
'''

schema_status = preserve_json(ICIM_SCHEMA, schema)
validator_status = preserve_text(
	VALIDATOR, validator_source
)

# 10. Load the preserved validator.

spec = importlib.util.spec_from_file_location(
	"ep003_icim_validator", VALIDATOR
)

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

validate = module.validate_icim

# 11. Create a synthetic test fixture.

fixture = {
	"schema_version": "1.0.0",
	"session_id": "ICIM_SCHEMA_TEST_ONLY",
	"treatment": "GD1",
	"interaction_step": 0,
	"contextual_knowledge": [
		{
			"id": "K001",
			"source_file": "initial_requirements.json",
			"location": "/requirements/0",
			"description": "Synthetic fixture requirement.",
			"evidence_type": "explicit_requirement"
		}
	],
	"intentions": [
		{
			"id": "V001",
			"type": "goal",
			"description": "Synthetic goal.",
			"importance": None,
			"status": "confirmed",
			"uncertainty": None,
			"authority": "undetermined",
			"evidence_ids": ["K001"],
			"acceptance_criteria": []
		},
		{
			"id": "V002",
			"type": "functional",
			"description": "Synthetic candidate function.",
			"importance": None,
			"status": "proposed",
			"uncertainty": None,
			"authority": "undetermined",
			"evidence_ids": ["K001"],
			"acceptance_criteria": []
		}
	],
	"relationships": [
		{
			"id": "E001",
			"source_id": "V002",
			"target_id": "V001",
			"type": "operationalizes",
			"rationale": "Synthetic relationship.",
			"evidence_ids": ["K001"]
		}
	],
	"decisions": [
		{
			"id": "CD001",
			"description": "Synthetic unresolved decision.",
			"affected_intention_ids": ["V002"],
			"alternatives": [
				{
					"id": "A001",
					"description": "Synthetic alternative one."
				},
				{
					"id": "A002",
					"description": "Synthetic alternative two."
				}
			],
			"authority": "undetermined",
			"status": "unresolved",
			"selected_alternative_id": None,
			"evidence_ids": ["K001"],
			"rationale": "Additional information is required."
		}
	],
	"history": [
		{
			"id": "H001",
			"interaction_step": 0,
			"event_type": "model_initialisation",
			"affected_entity_ids": [
				"V001", "V002", "E001", "CD001"
			],
			"evidence_ids": ["K001"],
			"description": "Synthetic initial model."
		}
	]
}

# 12. Execute positive and negative tests.

tests = []

def check(name, model, expected_valid):
	errors = validate(model)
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

check("Valid initial ICIM", fixture, True)

bad = deepcopy(fixture)
bad["intentions"][0]["type"] = "invalid"
check("Invalid intention type", bad, False)

bad = deepcopy(fixture)
bad["intentions"][0]["status"] = "assumed"
check("Invalid validation status", bad, False)

bad = deepcopy(fixture)
bad["intentions"][0]["uncertainty"] = 1.5
check("Invalid uncertainty range", bad, False)

bad = deepcopy(fixture)
duplicate = deepcopy(bad["intentions"][0])
duplicate["description"] = "Duplicate identifier."
bad["intentions"].append(duplicate)
check("Duplicate intention identifier", bad, False)

bad = deepcopy(fixture)
bad["relationships"][0]["target_id"] = "V999"
check("Dangling relationship", bad, False)

bad = deepcopy(fixture)
bad["intentions"][0]["evidence_ids"] = ["K999"]
check("Unknown evidence identifier", bad, False)

bad = deepcopy(fixture)
bad["intentions"][0]["evidence_ids"] = []
check("Confirmed intention without evidence", bad, False)

bad = deepcopy(fixture)
bad["decisions"][0]["affected_intention_ids"] = ["V999"]
check("Unknown decision intention", bad, False)

bad = deepcopy(fixture)
bad["decisions"][0]["status"] = "resolved"
check("Resolved decision without selection", bad, False)

bad = deepcopy(fixture)
bad["decisions"][0]["selected_alternative_id"] = "A999"
check("Unknown selected alternative", bad, False)

bad = deepcopy(fixture)
bad["decisions"][0]["selected_alternative_id"] = "A001"
check("Unresolved decision with selection", bad, False)

bad = deepcopy(fixture)
bad["history"][0]["affected_entity_ids"] = ["V999"]
check("Unknown history entity", bad, False)

bad = deepcopy(fixture)
bad["contextual_knowledge"][0]["source_file"] = (
	"reference_intentions.json"
)
check("Non-public evidence source", bad, False)

bad = deepcopy(fixture)
bad["treatment"] = "GD0"
check("Incorrect ICIM treatment", bad, False)

bad = deepcopy(fixture)
bad["interaction_step"] = 1
check("Unexpected interaction step", bad, False)

bad = deepcopy(fixture)
bad["decisions"][0]["alternatives"][1]["id"] = "A001"
check("Duplicate alternative identifier", bad, False)

assert len(tests) == 17
assert all(test["passed"] for test in tests)

# 13. Preserve validation evidence.

report = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.8.3",
	"schema_version": "1.0.0",
	"status": "STRUCTURAL_VALIDATION_PASSED",
	"manuscript_alignment": {
		"section": "3.1.2",
		"equations": [7, 8, 9, 10, 11, 12]
	},
	"schema_sha256": sha256(ICIM_SCHEMA),
	"validator_sha256": sha256(VALIDATOR),
	"treatment_design_sha256": sha256(DESIGN),
	"detection_schema_sha256": sha256(DETECTION_SCHEMA),
	"formal_components": ["V", "E", "K", "D", "H"],
	"synthetic_fixture": fixture,
	"tests": tests,
	"tests_passed": len(tests),
	"semantic_validation": False,
	"limitations": [
		"Evidence relevance requires semantic assessment.",
		"Evidence locations are not yet verified against source content.",
		"Estimated importance and uncertainty are not calibrated.",
		"Structural validation does not establish decision authorisation.",
		"Schema supports the initial interaction step only.",
		"Agent-generated acceptance criteria are not evaluation references."
	]
}

report_status = preserve_json(TEST_REPORT, report)

# 14. Report completion.

print("=" * 60)
print("EP003.8.3 — ICIM REPRESENTATION SCHEMA")
print("=" * 60)

print("Treatment design checksum: VERIFIED")
print("Detection schema checksum: VERIFIED")
print("Formal ICIM components: 5")
print("Intention entity fields: 9")
print("Intention types: 6")
print("Validation states: 4")
print("Relationship types: 6")
print("JSON Schema validation: PASSED")
print("Referential integrity validation: ENABLED")
print("Identifier uniqueness validation: ENABLED")
print("Synthetic tests passed:", len(tests))
print()

for name, path, status in [
	("ICIM schema", ICIM_SCHEMA, schema_status),
	("ICIM validator", VALIDATOR, validator_status),
	("Validation report", TEST_REPORT, report_status)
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