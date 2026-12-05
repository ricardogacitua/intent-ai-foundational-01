
from enum import Enum

from pydantic import (
	BaseModel,
	Field,
	model_validator
)

from models.intention import DecisionAuthority


class DecisionStatus(str, Enum):

	UNRESOLVED = "unresolved"
	AUTHORIZED = "authorized"
	RESOLVED = "resolved"
	DEFERRED = "deferred"


class Alternative(BaseModel):

	id: str

	description: str

	probability: float = Field(
		default=0.0,
		ge=0.0,
		le=1.0
	)

	feasible: bool = True


class Decision(BaseModel):

	id: str

	description: str

	alternatives: list[Alternative]

	affected_intentions: list[str] = Field(
		default_factory=list
	)

	authority: DecisionAuthority = (
		DecisionAuthority.UNDETERMINED
	)

	status: DecisionStatus = (
		DecisionStatus.UNRESOLVED
	)

	selected_alternative: str | None = None

	authorized_alternatives: list[str] = Field(
		default_factory=list
	)

	uncertainty: float = Field(
		default=1.0,
		ge=0.0,
		le=1.0
	)

	expected_loss: float = Field(
		default=0.0,
		ge=0.0
	)

	clarification_cost: float = Field(
		default=1.0,
		gt=0.0
	)

	mandatory_authorization: bool = False

	clarification_question: str = ""

	@model_validator(mode="after")
	def validate_alternatives(self):

		ids = [a.id for a in self.alternatives]

		if not ids:
			raise ValueError(
				"A decision requires alternatives."
			)

		if len(ids) != len(set(ids)):
			raise ValueError(
				"Duplicate alternative identifiers."
			)

		if self.selected_alternative is not None:
			if self.selected_alternative not in ids:
				raise ValueError(
					"Unknown selected alternative."
				)

		return self

	def probabilities(self) -> dict[str, float]:

		return {
			a.id: a.probability
			for a in self.alternatives
		}

	def feasible_alternatives(self):

		return [
			a for a in self.alternatives
			if a.feasible
		]

	def authorized(self, alternative_id: str):

		feasible = {
			a.id for a in self.feasible_alternatives()
		}

		if alternative_id not in feasible:
			return False

		if alternative_id in self.authorized_alternatives:
			return True

		return (
			self.authority == DecisionAuthority.DELEGATED
			and not self.mandatory_authorization
		)

	def resolve(self, alternative_id: str):

		if not self.authorized(alternative_id):
			raise PermissionError(
				f"Unauthorized decision: {self.id}"
			)

		self.selected_alternative = alternative_id
		self.status = DecisionStatus.RESOLVED

	def defer(self):

		self.selected_alternative = None
		self.status = DecisionStatus.DEFERRED
