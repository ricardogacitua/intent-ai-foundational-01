
import json

from models.icim import ICIM
from models.intention import Intention
from models.decision import Decision


class IntentionExtractor:

	def __init__(self, client):

		self.client = client

	def build_prompt(self, task):

		schema = {
			"intentions": Intention.model_json_schema(),
			"decisions": Decision.model_json_schema()
		}

		return f"""
You are a requirements engineering analyst.

Analyze the following initial requirements.

REQUIREMENTS:
{task.initial_requirements}

PUBLIC CONTEXT:
{json.dumps(task.context, indent=2)}

DEVELOPMENT CONSTRAINTS:
{json.dumps(task.development_constraints)}

Identify:

1. Explicit stakeholder intentions.
2. Implicit or inferred intentions.
3. Functional and quality expectations.
4. Business rules and constraints.
5. Unresolved decisions.
6. Alternative interpretations.
7. Supporting evidence.
8. Decision authority.

Rules:

- Do not treat inferred intentions as confirmed.
- Do not invent stakeholder authorization.
- Distinguish confidence from authority.
- Use unique local intention and decision identifiers.
- Identify mutually exclusive decision alternatives.
- Use undetermined authority when evidence is insufficient.
- Provide clarification questions for unresolved decisions.
- Do not commit to any unresolved alternative.

Use the following schemas:

{json.dumps(schema, indent=2)}

Return only a JSON object with this structure:

{{
	"intentions": [],
	"decisions": []
}}
"""

	@staticmethod
	def parse_response(response):

		response = response.strip()

		if response.startswith("```"):
			lines = response.splitlines()
			response = "\n".join(lines[1:-1])

		return json.loads(response)

	def extract(self, task):

		prompt = self.build_prompt(task)

		response = self.client.complete(prompt)

		data = self.parse_response(response)

		model = ICIM(task_id=task.id)

		for item in data.get("intentions", []):

			intention = Intention.model_validate(item)

			if intention.is_confirmed():

				supported = any(
					evidence.content.strip()
					and evidence.content
					in task.initial_requirements
					for evidence in intention.evidence
				)

				if not supported:
					from models.intention import EpistemicStatus

					intention.status = (
						EpistemicStatus.PROPOSED
					)

			model.add_intention(intention)

		for item in data.get("decisions", []):

			decision = Decision.model_validate(item)

			# Initial extraction cannot grant authority.
			decision.authorized_alternatives = []
			decision.selected_alternative = None

			from models.decision import DecisionStatus

			decision.status = DecisionStatus.UNRESOLVED

			unknown = (
				set(decision.affected_intentions)
				- set(model.intentions)
			)

			if unknown:
				raise ValueError(
					f"Unknown intention references: {unknown}"
				)

			model.add_decision(decision)

		model.history.append({
			"event": "initial_extraction",
			"intention_count": len(model.intentions),
			"decision_count": len(model.decisions)
		})

		return model
