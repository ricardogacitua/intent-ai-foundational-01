python3 - <<'PY'
import json
import hashlib
from pathlib import Path

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"

APPROVAL = (
	EP003 / "experimental_protocol"
	/ "EP003_semantic_reference_approval_v1.0.0.json"
)

DESIGN = (
	EP003 / "experimental_protocol"
	/ "EP003_detection_treatment_design_v1.0.0.json"
)

SCHEMA = (
	EP003 / "detection"
	/ "EP003_detection_output_schema_v1.0.0.json"
)

EXPECTED_APPROVAL_SHA = "94dc3231f40584df07992467ac913b4da29d31c6dac92df0661a7d9be29c0f6d"

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

def preserve(path, content):
	path.parent.mkdir(parents=True, exist_ok=True)

	if path.exists():
		assert load(path) == content, (
			f"Existing artefact differs: {path}"
		)
		return "EXISTING_RECORD_VERIFIED"

	with path.open("x", encoding="utf-8") as f:
		json.dump(content, f, indent=2, ensure_ascii=False)

	return "NEW_RECORD_CREATED"

# 1. Verify the approved semantic reference.

assert sha256(APPROVAL) == EXPECTED_APPROVAL_SHA

approval = load(APPROVAL)

assert approval["status"] == "RESEARCHER_APPROVED_NOT_FROZEN"
assert approval["campaign_authorised"] is False
assert approval["reference_frozen"] is False

# 2. Preserve the approved treatment design.

design = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"evaluation_dimension": "ED2",
	"design_version": "1.0.0",
	"status": "RESEARCHER_APPROVED_NOT_FROZEN",
	"semantic_reference_approval_sha256":
		EXPECTED_APPROVAL_SHA,
	"researcher_approval": {
		"method": "explicit_conversational_approval",
		"verbatim_response": "Ok. They are approved"
	},
	"treatments": {
		"GD0": {
			"name": "Direct intention gap detection",
			"explicit_intention_representation": False,
			"structured_authority_reasoning": False,
			"detection_method": "DIRECT",
			"competitive_baseline": True
		},
		"GD1": {
			"name": "ICIM-based intention gap detection",
			"explicit_intention_representation": True,
			"structured_authority_reasoning": True,
			"detection_method": "REPRESENTATION_BASED"
		}
	},
	"common_conditions": {
		"public_inputs": [
			"initial_requirements.json",
			"input_domain.json",
			"public_interface.json"
		],
		"same_model": True,
		"comparable_computational_conditions": True,
		"common_detection_schema": True,
		"stakeholder_interaction": False,
		"software_generation": False,
		"hidden_reference_access": False,
		"record_computational_costs": True
	},
	"local_hypotheses": [
		{
			"id": "EP003-H01",
			"description": "Explicit intention representation improves gap detection recall.",
			"metric": "GDR",
			"expected_direction": "GD1_GT_GD0"
		},
		{
			"id": "EP003-H02",
			"description": "Explicit intention representation improves overall detection quality.",
			"metric": "GDF1",
			"expected_direction": "GD1_GT_GD0"
		},
		{
			"id": "EP003-H03",
			"description": "Explicit intention representation improves the detection of consequential gaps.",
			"metric": "CWGR",
			"expected_direction": "GD1_GT_GD0"
		},
		{
			"id": "EP003-H04",
			"description": "Explicit authority representation reduces inappropriate classification of delegated decisions as stakeholder intention gaps.",
			"metric": "NEGATIVE_CONTROL_ERRORS",
			"expected_direction": "GD1_LT_GD0"
		}
	],
	"primary_metric": "GDF1",
	"primary_reference": "A",
	"sensitivity_reference": "A-S",
	"exploratory_reference": "B",
	"limitations": [
		"Single synthetic benchmark.",
		"GD1 combines representation and structured reasoning.",
		"Individual mechanism effects are not isolated.",
		"Local hypotheses do not replace manuscript hypotheses.",
		"Independent semantic validation has not been performed."
	],
	"protocol_frozen": False,
	"campaign_authorised": False
}

# 3. Define reusable schema components.

nonempty_string = {
	"type": "string",
	"minLength": 1,
	"pattern": "\\S"
}

string_array = {
	"type": "array",
	"items": nonempty_string,
	"uniqueItems": True
}

evidence_schema = {
	"type": "object",
	"additionalProperties": False,
	"required": [
		"source_file",
		"location",
		"observation"
	],
	"properties": {
		"source_file": {
			"enum": [
				"initial_requirements.json",
				"input_domain.json",
				"public_interface.json"
			]
		},
		"location": nonempty_string,
		"observation": nonempty_string
	}
}

gap_properties = {
	"detected_gap_id": {
		"type": "string",
		"pattern": "^DG[0-9]{3,}$"
	},
	"gap_type": {
		"enum": [
			"omission",
			"misinterpretation",
			"unsupported_inference",
			"unresolved_ambiguity",
			"conflict",
			"unauthorized_decision"
		]
	},
	"description": nonempty_string,
	"affected_intentions": {
		**string_array,
		"minItems": 1
	},
	"associated_decision": nonempty_string,
	"alternative_interpretations": string_array,
	"public_evidence": {
		"type": "array",
		"minItems": 1,
		"items": {"$ref": "#/$defs/public_evidence"}
	},
	"potential_consequences": string_array,
	"authority_assessment": {
		"enum": [
			"stakeholder",
			"shared",
			"delegated",
			"undetermined"
		]
	},
	"clarification_required": {
		"enum": [
			"yes",
			"no",
			"undetermined"
		]
	},
	"clarification_question": {
		"anyOf": [
			nonempty_string,
			{"type": "null"}
		]
	}
}

gap_schema = {
	"type": "object",
	"additionalProperties": False,
	"required": list(gap_properties),
	"properties": gap_properties,
	"allOf": [
		{
			"if": {
				"properties": {
					"clarification_required": {
						"const": "yes"
					}
				}
			},
			"then": {
				"properties": {
					"clarification_question":
						nonempty_string
				}
			}
		},
		{
			"if": {
				"properties": {
					"clarification_required": {
						"const": "no"
					}
				}
			},
			"then": {
				"properties": {
					"clarification_question": {
						"type": "null"
					}
				}
			}
		}
	]
}

delegated_schema = {
	"type": "object",
	"additionalProperties": False,
	"required": [
		"local_decision_id",
		"description",
		"public_evidence",
		"rationale"
	],
	"properties": {
		"local_decision_id": {
			"type": "string",
			"pattern": "^DD[0-9]{3,}$"
		},
		"description": nonempty_string,
		"public_evidence": {
			"type": "array",
			"minItems": 1,
			"items": {"$ref": "#/$defs/public_evidence"}
		},
		"rationale": nonempty_string
	}
}

# 4. Construct the common detection schema.

schema = {
	"$schema": "https://json-schema.org/draft/2020-12/schema",
	"title": "INTENT-AI EP003 Detection Output",
	"description": (
		"Treatment-neutral representation of detected "
		"intention gaps and delegated decisions."
	),
	"type": "object",
	"additionalProperties": False,
	"required": [
		"schema_version",
		"session_id",
		"treatment",
		"detected_gaps",
		"delegated_decisions"
	],
	"properties": {
		"schema_version": {
			"const": "1.0.0"
		},
		"session_id": nonempty_string,
		"treatment": {
			"enum": ["GD0", "GD1"]
		},
		"detected_gaps": {
			"type": "array",
			"items": {"$ref": "#/$defs/detected_gap"}
		},
		"delegated_decisions": {
			"type": "array",
			"items": {"$ref": "#/$defs/delegated_decision"}
		}
	},
	"$defs": {
		"public_evidence": evidence_schema,
		"detected_gap": gap_schema,
		"delegated_decision": delegated_schema
	}
}

# 5. Perform structural consistency checks.

assert len(design["treatments"]) == 2
assert len(design["local_hypotheses"]) == 4
assert len(gap_properties) == 11

assert len(
	gap_properties["gap_type"]["enum"]
) == 6

assert set(schema["required"]) == set(
	schema["properties"]
)

assert set(gap_schema["required"]) == set(
	gap_schema["properties"]
)

assert schema["additionalProperties"] is False

# 6. Test JSON Schema validation if available.

try:
	from jsonschema import Draft202012Validator

except ImportError:
	validation_status = "DEFERRED_JSONSCHEMA_NOT_INSTALLED"
	tests_passed = 0

else:
	Draft202012Validator.check_schema(schema)

	validator = Draft202012Validator(schema)

	# Empty detections are valid experimental outcomes.
	valid = {
		"schema_version": "1.0.0",
		"session_id": "SCHEMA_TEST_ONLY",
		"treatment": "GD0",
		"detected_gaps": [],
		"delegated_decisions": []
	}

	assert validator.is_valid(valid)

	assert validator.is_valid({
		**valid,
		"treatment": "GD1"
	})

	assert not validator.is_valid({
		**valid,
		"treatment": "INVALID"
	})

	assert not validator.is_valid({
		**valid,
		"reference_matches": []
	})

	assert not validator.is_valid({
		**valid,
		"detected_gaps": [{}]
	})

	assert not validator.is_valid({
		**valid,
		"delegated_decisions": [{}]
	})

	tests_passed = 6
	validation_status = "PASSED"

# 7. Preserve artefacts without overwriting.

design_status = preserve(DESIGN, design)
schema_status = preserve(SCHEMA, schema)

# 8. Report completion.

print("=" * 60)
print("EP003.8.2 — DETECTION OUTPUT SCHEMA")
print("=" * 60)

print("Reference approval checksum: VERIFIED")
print("Treatment design: APPROVED")
print("Treatments:", len(design["treatments"]))
print("Local hypotheses:", len(design["local_hypotheses"]))
print("Principal metric:", design["primary_metric"])
print("Gap categories:", 6)
print("Gap record fields:", len(gap_properties))
print("Delegated decision representation: ENABLED")
print("Structural consistency: VERIFIED")
print("JSON Schema validation:", validation_status)
print("Schema tests passed:", tests_passed)
print()

print("Treatment design preservation:", design_status)
print("Treatment design:", DESIGN)
print("Treatment design SHA-256:", sha256(DESIGN))
print()

print("Schema preservation:", schema_status)
print("Detection schema:", SCHEMA)
print("Detection schema SHA-256:", sha256(SCHEMA))
print()

print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print("Original EP002 files modified: 0")
print("Existing evidence overwritten: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY