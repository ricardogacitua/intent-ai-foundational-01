
from enum import Enum
from uuid import uuid4

from pydantic import BaseModel, Field


class GapType(str, Enum):

	OMISSION = "omission"
	AMBIGUITY = "ambiguity"
	MISINTERPRETATION = "misinterpretation"
	UNSUPPORTED_ASSUMPTION = "unsupported_assumption"
	CONFLICT = "conflict"
	AUTHORITY = "authority"


class GapStatus(str, Enum):

	OPEN = "open"
	RESOLVED = "resolved"
	DEFERRED = "deferred"


class IntentionGap(BaseModel):

	id: str = Field(
		default_factory=lambda: str(uuid4())
	)

	gap_type: GapType

	description: str

	affected_intentions: list[str] = Field(
		default_factory=list
	)

	decision_id: str | None = None

	uncertainty: float = Field(
		default=1.0,
		ge=0.0,
		le=1.0
	)

	consequence: float = Field(
		default=0.0,
		ge=0.0
	)

	status: GapStatus = GapStatus.OPEN

	evidence_ids: list[str] = Field(
		default_factory=list
	)

	@property
	def estimated_risk(self) -> float:

		return self.uncertainty * self.consequence

	def resolve(self):

		self.status = GapStatus.RESOLVED

	def defer(self):

		self.status = GapStatus.DEFERRED
