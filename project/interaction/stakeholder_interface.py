
from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class ClarificationRequest(BaseModel):

	decision_id: str
	question: str


class ClarificationResponse(BaseModel):

	decision_id: str

	answered: bool

	response: str

	authorized_alternative: str | None = None

	evidence_id: str | None = None

	cost: float = Field(
		default=1.0,
		gt=0
	)


class StakeholderInterface(ABC):

	@abstractmethod
	def ask(
		self,
		request: ClarificationRequest
	) -> ClarificationResponse:

		raise NotImplementedError
