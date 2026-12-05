import json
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
