import json

from models.intention import Evidence

from models.gap import GapStatus

from framework.intention_extractor import (
	IntentionExtractor
)


class ModelRefiner:

	def __init__(self, client=None):

		self.client = client

	def interpret_response(
		self,
		decision,
		response
	):

		if response.authorized_alternative is not None:

			return response.authorized_alternative

		if self.client is None:

			return None

		alternatives = [
			alternative.model_dump(mode="json")
			for alternative in decision.alternatives
		]

		prompt = f"""
Determine whether the stakeholder response explicitly
authorizes one of the local decision alternatives.

Decision:
{decision.description}

Alternatives:
{json.dumps(alternatives)}

Stakeholder response:
{response.response}

Do not infer authorization from silence.

If the response is insufficient, return null.

Return JSON:

{{"authorized_alternative": null}}
"""

		result = self.client.complete(prompt)

		data = IntentionExtractor.parse_response(result)

		return data.get("authorized_alternative")

	def refine(
		self,
		model,
		response
	):

		model.history.append({
			"event": "stakeholder_response",
			"response": response.model_dump(mode="json")
		})

		if not response.answered:

			return model

		decision = model.decisions.get(
			response.decision_id
		)

		if decision is None:

			return model

		alternative_id = self.interpret_response(
			decision,
			response
		)

		alternatives = {
			alternative.id: alternative
			for alternative in decision.alternatives
		}

		if alternative_id not in alternatives:

			return model

		if not alternatives[alternative_id].feasible:

			return model

		# Record explicit authorization.

		if alternative_id not in decision.authorized_alternatives:

			decision.authorized_alternatives.append(
				alternative_id
			)

		# Update interpretation probabilities.

		for alternative in decision.alternatives:

			alternative.probability = float(
				alternative.id == alternative_id
			)

		# Resolve uncertainty and estimated decision loss.

		decision.uncertainty = 0.0

		decision.expected_loss = 0.0

		decision.resolve(alternative_id)

		# Preserve stakeholder evidence and provenance.

		evidence = Evidence(
			source_id=(
				response.evidence_id or "stakeholder"
			),
			source_type="stakeholder_response",
			content=response.response
		)

		for intention_id in decision.affected_intentions:

			intention = model.intentions.get(
				intention_id
			)

			if intention is not None:

				intention.add_evidence(evidence)

		# Resolve ambiguity and authority gaps
		# associated with the clarified decision.

		for gap in model.gaps.values():

			if (
				gap.decision_id == decision.id
				and gap.status == GapStatus.OPEN
				and gap.gap_type.value in {
					"ambiguity",
					"authority"
				}
			):

				gap.resolve()

		return model