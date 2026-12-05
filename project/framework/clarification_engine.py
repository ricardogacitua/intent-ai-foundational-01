
from dataclasses import dataclass

from models.decision import DecisionStatus
from models.intention import DecisionAuthority


@dataclass
class ClarificationCandidate:

	decision_id: str

	question: str

	uncertainty: float

	information_value: float

	cost: float

	requires_authorization: bool

	@property
	def priority(self):

		return self.information_value / self.cost


class ClarificationEngine:

	def __init__(
		self,
		policy="consequence",
		threshold=0.0
	):

		self.policy = policy
		self.threshold = threshold

	def candidates(
		self,
		model,
		information_values
	):

		result = []

		for decision in model.decisions.values():

			if decision.status != DecisionStatus.UNRESOLVED:
				continue

			requires_authorization = (

				decision.mandatory_authorization

				or decision.authority in {
					DecisionAuthority.STAKEHOLDER,
					DecisionAuthority.SHARED,
					DecisionAuthority.UNDETERMINED
				}

			)

			candidate = ClarificationCandidate(

				decision_id=decision.id,

				question=(
					decision.clarification_question
					or f"Please clarify: {decision.description}"
				),

				uncertainty=decision.uncertainty,

				information_value=information_values.get(
					decision.id, 0.0
				),

				cost=decision.clarification_cost,

				requires_authorization=requires_authorization
			)

			if (
				requires_authorization
				or candidate.priority > self.threshold
			):

				result.append(candidate)

		return result

	def rank(self, candidates):

		def score(candidate):

			if self.policy == "uncertainty":
				return candidate.uncertainty

			if self.policy == "consequence":
				return candidate.priority

			if self.policy == "unprioritized":
				return 0.0

			raise ValueError("Unknown policy.")

		return sorted(

			candidates,

			key=lambda c: (
				c.requires_authorization,
				score(c)
			),

			reverse=True
		)

	def select(
		self,
		candidates,
		remaining_budget
	):

		for candidate in self.rank(candidates):

			if candidate.cost <= remaining_budget:

				return candidate

		return None
