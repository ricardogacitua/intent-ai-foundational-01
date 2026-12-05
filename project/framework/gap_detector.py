
import json

from models.gap import (
	IntentionGap,
	GapType,
	GapStatus
)

from models.intention import (
	EpistemicStatus,
	DecisionAuthority
)

from models.decision import DecisionStatus


class GapDetector:

	def __init__(self, client=None):

		self.client = client

	def rule_based_detection(self, model):

		gaps = []

		for intention in model.intentions.values():

			if intention.status == EpistemicStatus.PROPOSED:

				gaps.append(
					IntentionGap(
						gap_type=GapType.UNSUPPORTED_ASSUMPTION,
						description=(
							"Unconfirmed intention: "
							+ intention.description
						),
						affected_intentions=[intention.id],
						uncertainty=1 - intention.confidence
					)
				)

		for decision in model.decisions.values():

			if decision.status != DecisionStatus.UNRESOLVED:
				continue

			if len(decision.alternatives) > 1:

				gaps.append(
					IntentionGap(
						gap_type=GapType.AMBIGUITY,
						description=decision.description,
						decision_id=decision.id,
						affected_intentions=(
							decision.affected_intentions
						),
						uncertainty=decision.uncertainty,
						consequence=decision.expected_loss
					)
				)

			if (
				decision.authority
				!= DecisionAuthority.DELEGATED
				or decision.mandatory_authorization
			):

				gaps.append(
					IntentionGap(
						gap_type=GapType.AUTHORITY,
						description=(
							"Authorization required: "
							+ decision.description
						),
						decision_id=decision.id,
						affected_intentions=(
							decision.affected_intentions
						),
						uncertainty=decision.uncertainty
					)
				)

		for relation in model.relationships:

			if relation.relation_type.value == "conflicts_with":

				gaps.append(
					IntentionGap(
						gap_type=GapType.CONFLICT,
						description=(
							f"Conflict between "
							f"{relation.source} "
							f"and {relation.target}"
						),
						affected_intentions=[
							relation.source,
							relation.target
						]
					)
				)

		return gaps

	def semantic_detection(self, task, model):

		if self.client is None:
			return []

		prompt = f"""
Analyze the requirements and current intention model.

REQUIREMENTS:
{task.initial_requirements}

MODEL:
{model.model_dump_json(indent=2)}

Identify potential:

- omissions
- ambiguities
- misinterpretations
- unsupported assumptions
- conflicts
- authority violations

Do not assume access to hidden stakeholder intentions.

Treat omissions as candidate omissions, not established facts.

Use only existing intention and decision identifiers.

Return a JSON object containing a "gaps" array.

Each gap must conform to:

{json.dumps(IntentionGap.model_json_schema())}
"""

		response = self.client.complete(prompt)

		from framework.intention_extractor import (
			IntentionExtractor
		)

		data = IntentionExtractor.parse_response(response)

		return [
			IntentionGap.model_validate(item)
			for item in data.get("gaps", [])
		]

	def detect(self, task, model):

		candidates = self.rule_based_detection(model)

		candidates.extend(
			self.semantic_detection(task, model)
		)

		existing = {
			self.signature(g)
			for g in model.gaps.values()
		}

		for gap in candidates:

			if gap.decision_id is not None:
				if gap.decision_id not in model.decisions:
					continue

			if not set(gap.affected_intentions).issubset(
				model.intentions
			):
				continue

			signature = self.signature(gap)

			if signature not in existing:

				model.add_gap(gap)

				existing.add(signature)

		return model.open_gaps()

	@staticmethod
	def signature(gap):

		return (
			gap.gap_type.value,
			gap.decision_id,
			tuple(sorted(gap.affected_intentions)),
			gap.description.strip().lower()
		)

	@staticmethod
	def characterize(model):

		distribution = {
			gap_type.value: 0
			for gap_type in GapType
		}

		for gap in model.open_gaps():

			distribution[gap.gap_type.value] += 1

		return distribution
