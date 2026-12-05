
from models.intention import EpistemicStatus
from models.decision import DecisionStatus


class SpecificationGenerator:

	def generate(self, task, model):

		specification = {

			"task_id": task.id,

			"title": task.title,

			"initial_requirements": (
				task.initial_requirements
			),

			"context": task.context,

			"development_constraints": (
				task.development_constraints
			),

			"validated_requirements": [],

			"unconfirmed_intentions": [],

			"authorized_decisions": [],

			"unresolved_decisions": [],

			"open_gaps": [],

			"traceability": []
		}

		for intention in model.intentions.values():

			item = {

				"id": intention.id,

				"description": intention.description,

				"type": intention.intention_type.value,

				"mandatory": intention.mandatory,

				"importance": intention.importance,

				"acceptance_criteria": (
					intention.acceptance_criteria
				)
			}

			if intention.status == EpistemicStatus.CONFIRMED:

				specification[
					"validated_requirements"
				].append(item)

			elif intention.status != EpistemicStatus.REJECTED:

				specification[
					"unconfirmed_intentions"
				].append(item)

			specification["traceability"].append({

				"intention_id": intention.id,

				"evidence": [
					e.model_dump(mode="json")
					for e in intention.evidence
				]
			})

		for decision in model.decisions.values():

			item = {

				"id": decision.id,

				"description": decision.description,

				"authority": decision.authority.value,

				"affected_intentions": (
					decision.affected_intentions
				)
			}

			if (
				decision.status == DecisionStatus.RESOLVED
				and decision.selected_alternative is not None
				and decision.authorized(
					decision.selected_alternative
				)
			):

				item["selected_alternative"] = next(
					a.model_dump(mode="json")
					for a in decision.alternatives
					if a.id == decision.selected_alternative
				)

				specification[
					"authorized_decisions"
				].append(item)

			else:

				item["alternatives"] = [
					a.model_dump(mode="json")
					for a in decision.alternatives
				]

				specification[
					"unresolved_decisions"
				].append(item)

		specification["open_gaps"] = [

			gap.model_dump(mode="json")

			for gap in model.open_gaps()
		]

		specification["generation_policy"] = [

			"Implement validated requirements.",

			"Preserve authorized decisions.",

			"Do not silently commit to restricted "
			"unresolved decisions.",

			"Treat unconfirmed intentions as hypotheses.",

			"Represent unresolved behavior explicitly.",

			"Document all consequential implementation decisions."
		]

		return specification
