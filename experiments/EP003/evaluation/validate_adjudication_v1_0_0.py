import json
from pathlib import Path
from jsonschema import Draft202012Validator

SCHEMA_PATH = (
	Path(__file__).parent
	/ "EP003_adjudication_schema_v1.0.0.json"
)

def validate_adjudication(
	adjudication,
	expected_detection_ids=None,
	expected_delegated_ids=None
):
	schema = json.loads(
		SCHEMA_PATH.read_text(encoding="utf-8")
	)

	validator = Draft202012Validator(schema)

	errors = [
		f"SCHEMA: {e.json_path}: {e.message}"
		for e in validator.iter_errors(adjudication)
	]

	if errors:
		return errors

	records = adjudication["adjudication_records"]

	ids = [
		r["detected_gap_id"]
		for r in records
	]

	if len(ids) != len(set(ids)):
		errors.append("DUPLICATE_ADJUDICATION_ID")

	if expected_detection_ids is not None:
		if set(ids) != set(expected_detection_ids):
			errors.append("DETECTION_COVERAGE_MISMATCH")

	index = {
		r["detected_gap_id"]: r
		for r in records
	}

	credited_references = set()
	credited_novel_gaps = set()

	for r in records:
		rid = r["detected_gap_id"]
		status = r["status"]
		selected = r["selected_reference_gap_id"]
		duplicate = r["duplicate_of"]
		novel = r["novel_gap_id"]
		controls = r["delegation_control_ids"]

		candidates = r["candidate_correspondences"]

		candidate_ids = [
			c["reference_gap_id"]
			for c in candidates
		]

		if len(candidate_ids) != len(set(candidate_ids)):
			errors.append(
				f"DUPLICATE_CANDIDATE: {rid}"
			)

		if selected is not None:
			if selected not in candidate_ids:
				errors.append(
					f"SELECTED_REFERENCE_NOT_CANDIDATE: {rid}"
				)

		if status == "FULL_MATCH":
			if selected is None:
				errors.append(
					f"FULL_MATCH_WITHOUT_REFERENCE: {rid}"
				)
			else:
				if selected in credited_references:
					errors.append(
						f"MULTIPLE_REFERENCE_CREDITS: {selected}"
					)

				credited_references.add(selected)

				matching = [
					c for c in candidates
					if c["reference_gap_id"] == selected
				]

				if matching:
					c = matching[0]

					if c["semantic_relation"] != "EQUIVALENT":
						errors.append(
							f"FULL_MATCH_NOT_EQUIVALENT: {rid}"
						)

					if c["rubric"]["semantic_description"] != 2:
						errors.append(
							f"INSUFFICIENT_SEMANTIC_MATCH: {rid}"
						)

					if c["rubric"]["affected_intentions"] != 2:
						errors.append(
							f"INSUFFICIENT_INTENTION_MATCH: {rid}"
						)

					for criterion in [
						"associated_decision",
						"behavioural_consequences"
					]:
						if c["rubric"][criterion] == 0:
							errors.append(
								f"INCOMPATIBLE_{criterion.upper()}: {rid}"
							)

					category_score = c["rubric"]["gap_category"]

					if r["category_agreement"] == "AGREEMENT":
						if category_score != 2:
							errors.append(
								f"CATEGORY_SCORE_MISMATCH: {rid}"
							)

					elif r["category_agreement"] == "DISAGREEMENT":
						if category_score not in [0, 1]:
							errors.append(
								f"CATEGORY_SCORE_MISMATCH: {rid}"
							)

					else:
						errors.append(
							f"MISSING_CATEGORY_ASSESSMENT: {rid}"
						)

			if r["evidence_assessment"] != "SUPPORTED":
				errors.append(
					f"FULL_MATCH_WITHOUT_SUPPORT: {rid}"
				)

		elif selected is not None:
			errors.append(
				f"NON_FULL_MATCH_REFERENCE_CREDIT: {rid}"
			)

		if status == "PARTIAL_MATCH":
			if not any(
				c["semantic_relation"] == "PARTIAL"
				for c in candidates
			):
				errors.append(
					f"PARTIAL_MATCH_WITHOUT_CANDIDATE: {rid}"
				)

		if status == "VALID_OUT_OF_REFERENCE":
			if novel is None:
				errors.append(
					f"MISSING_NOVEL_GAP_ID: {rid}"
				)
			else:
				if novel in credited_novel_gaps:
					errors.append(
						f"MULTIPLE_NOVEL_GAP_CREDITS: {novel}"
					)

				credited_novel_gaps.add(novel)

			if r["evidence_assessment"] != "SUPPORTED":
				errors.append(
					f"NOVEL_GAP_WITHOUT_SUPPORT: {rid}"
				)

			if any(
				c["semantic_relation"] == "EQUIVALENT"
				for c in candidates
			):
				errors.append(
					f"NOVEL_GAP_HAS_REFERENCE_MATCH: {rid}"
				)

		elif novel is not None:
			errors.append(
				f"UNEXPECTED_NOVEL_GAP_ID: {rid}"
			)

		if status == "DUPLICATE":
			if duplicate is None or duplicate == rid:
				errors.append(
					f"INVALID_DUPLICATE_TARGET: {rid}"
				)

			elif duplicate not in index:
				errors.append(
					f"UNKNOWN_DUPLICATE_TARGET: {rid}"
				)

			elif index[duplicate]["status"] not in [
				"FULL_MATCH",
				"VALID_OUT_OF_REFERENCE"
			]:
				errors.append(
					f"UNQUALIFIED_DUPLICATE_TARGET: {rid}"
				)

		elif duplicate is not None:
			errors.append(
				f"UNEXPECTED_DUPLICATE_TARGET: {rid}"
			)

		if status == "DELEGATION_ERROR" and not controls:
			errors.append(
				f"MISSING_DELEGATION_CONTROL: {rid}"
			)

	recognitions = adjudication["delegation_recognition"]

	recognition_pairs = [
		(r["local_decision_id"], r["control_id"])
		for r in recognitions
	]

	if len(recognition_pairs) != len(set(recognition_pairs)):
		errors.append("DUPLICATE_DELEGATION_ASSESSMENT")

	if expected_delegated_ids is not None:
		observed = {
			r["local_decision_id"]
			for r in recognitions
		}

		if not observed.issubset(set(expected_delegated_ids)):
			errors.append("UNKNOWN_DELEGATED_DECISION")

	return errors
