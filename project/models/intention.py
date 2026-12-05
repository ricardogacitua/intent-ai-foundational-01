
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class IntentionType(str, Enum):

	GOAL = "goal"
	FUNCTIONAL = "functional"
	QUALITY = "quality"
	PREFERENCE = "preference"
	BUSINESS_RULE = "business_rule"
	CONSTRAINT = "constraint"
	PROHIBITION = "prohibition"


class EpistemicStatus(str, Enum):

	CONFIRMED = "confirmed"
	PROPOSED = "proposed"
	UNRESOLVED = "unresolved"
	REJECTED = "rejected"


class DecisionAuthority(str, Enum):

	STAKEHOLDER = "stakeholder"
	DELEGATED = "delegated"
	SHARED = "shared"
	UNDETERMINED = "undetermined"


class Evidence(BaseModel):

	source_id: str
	source_type: str
	content: str

	reliability: float = Field(
		default=1.0,
		ge=0.0,
		le=1.0
	)


class Intention(BaseModel):

	id: str = Field(
		default_factory=lambda: str(uuid4())
	)

	description: str

	intention_type: IntentionType

	importance: float = Field(
		default=1.0,
		gt=0.0
	)

	confidence: float = Field(
		default=0.5,
		ge=0.0,
		le=1.0
	)

	status: EpistemicStatus = (
		EpistemicStatus.UNRESOLVED
	)

	authority: DecisionAuthority = (
		DecisionAuthority.UNDETERMINED
	)

	mandatory: bool = False

	evidence: list[Evidence] = Field(
		default_factory=list
	)

	rationale: str = ""

	acceptance_criteria: list[str] = Field(
		default_factory=list
	)

	version: int = 1

	def add_evidence(self, evidence: Evidence):

		self.evidence.append(evidence)
		self.version += 1

	def confirm(self, evidence: Evidence):

		self.add_evidence(evidence)

		self.status = EpistemicStatus.CONFIRMED

	def reject(self, evidence: Evidence):

		self.add_evidence(evidence)

		self.status = EpistemicStatus.REJECTED

	def is_confirmed(self) -> bool:

		return self.status == (
			EpistemicStatus.CONFIRMED
		)

	def requires_authorization(self) -> bool:

		return self.authority != (
			DecisionAuthority.DELEGATED
		)
