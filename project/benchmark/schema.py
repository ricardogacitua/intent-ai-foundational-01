
from pydantic import BaseModel, Field, model_validator

from models.intention import IntentionType
from models.intention import DecisionAuthority
from models.gap import GapType


class PublicTask(BaseModel):

	id: str
	title: str
	domain: str
	initial_requirements: str

	context: dict = Field(default_factory=dict)

	development_constraints: list[str] = Field(
		default_factory=list
	)


class ReferenceIntention(BaseModel):

	id: str
	description: str
	intention_type: IntentionType

	weight: float = Field(gt=0)

	mandatory: bool = False

	acceptance_ids: list[str]

	initially_communicated: float = Field(
		ge=0,
		le=1
	)


class ReferenceDecision(BaseModel):

	id: str
	description: str

	alternatives: dict[str, str]

	acceptable_alternatives: list[str]

	preferred_alternative: str | None = None

	authority: DecisionAuthority

	affected_intentions: list[str]

	stakeholder_response: str

	clarification_available: bool = True

	@model_validator(mode="after")
	def validate_reference(self):

		if not self.acceptable_alternatives:
			raise ValueError("No acceptable alternatives.")

		if not set(self.acceptable_alternatives).issubset(
			self.alternatives
		):
			raise ValueError("Invalid acceptable alternative.")

		if self.preferred_alternative is not None:
			if self.preferred_alternative not in (
				self.acceptable_alternatives
			):
				raise ValueError("Invalid preferred alternative.")

		return self


class ReferenceGap(BaseModel):

	id: str
	gap_type: GapType
	description: str

	decision_id: str | None = None

	affected_intentions: list[str]

	consequence: float = Field(ge=0)


class ReferenceConsequence(BaseModel):

	decision_id: str
	selected_alternative: str
	preferred_alternative: str

	loss: float = Field(ge=0)


class AcceptanceCriterion(BaseModel):

	id: str

	description: str

	function_name: str

	arguments: dict = Field(default_factory=dict)

	expected: object

	mandatory: bool = False


class PrivateReference(BaseModel):

	task_id: str

	intentions: list[ReferenceIntention]

	decisions: list[ReferenceDecision]

	gaps: list[ReferenceGap]

	consequences: list[ReferenceConsequence]

	acceptance_tests: list[AcceptanceCriterion]


class BenchmarkTask(BaseModel):

	public: PublicTask

	reference: PrivateReference

	@model_validator(mode="after")
	def validate_task_id(self):

		if self.public.id != self.reference.task_id:
			raise ValueError("Task identifiers do not match.")

		return self
