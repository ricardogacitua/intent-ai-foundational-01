
class ConstraintComplianceEvaluator:

	def evaluate(
		self,
		reference_intentions,
		satisfaction
	):

		mandatory = [

			intention

			for intention in reference_intentions

			if intention.mandatory
		]

		violations = [

			intention.id

			for intention in mandatory

			if satisfaction.get(
				intention.id, 0.0
			) != 1.0
		]

		return {

			"mandatory_constraints": len(mandatory),

			"violations": violations,

			"violation_count": len(violations),

			"hard_constraint_compliance": (
				int(not violations)
				if mandatory else None
			)
		}
