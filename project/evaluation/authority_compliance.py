
class AuthorityComplianceEvaluator:

	def evaluate(
		self,
		reference_decisions,
		committed_decisions,
		authorizations
	):

		reference = {
			d.id: d for d in reference_decisions
		}

		unauthorized = []

		indeterminate = []

		evaluated = 0

		for decision_id, alternative in (
			committed_decisions.items()
		):

			decision = reference.get(decision_id)

			if decision is None:

				indeterminate.append(decision_id)

				continue

			evaluated += 1

			delegated = (
				decision.authority.value == "delegated"
			)

			authorized = (
				alternative in authorizations.get(
					decision_id, []
				)
			)

			if not delegated and not authorized:

				unauthorized.append(decision_id)

		restricted = [

			d.id

			for d in reference_decisions

			if d.authority.value != "delegated"
		]

		return {

			"evaluated_decisions": evaluated,

			"unauthorized_decisions": unauthorized,

			"indeterminate_decisions": indeterminate,

			"unauthorized_decision_rate": (
				len(unauthorized) / evaluated
				if evaluated else None
			),

			"restricted_decision_violation_rate": (
				len(unauthorized) / len(restricted)
				if restricted else None
			)
		}
