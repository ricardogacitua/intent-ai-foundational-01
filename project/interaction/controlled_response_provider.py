from interaction.stakeholder_interface import (
	StakeholderInterface,
	ClarificationResponse
)

from sklearn.feature_extraction.text import (
	TfidfVectorizer
)

from sklearn.metrics.pairwise import (
	cosine_similarity
)


class ControlledResponseProvider(
	StakeholderInterface
):

	def __init__(
		self,
		reference,
		threshold=0.15,
		question_matcher=None
	):

		self._decisions = list(reference.decisions)

		self.threshold = threshold

		self.question_matcher = question_matcher

		self.history = []

	def match_question(self, question):

		if not self._decisions:

			return None

		if self.question_matcher is not None:

			return self.question_matcher(
				question,
				self._decisions
			)

		descriptions = [
			decision.description
			+ " "
			+ " ".join(decision.alternatives.values())
			for decision in self._decisions
		]

		documents = [question] + descriptions

		vectorizer = TfidfVectorizer(
			ngram_range=(1, 2),
			stop_words="english"
		)

		vectors = vectorizer.fit_transform(documents)

		scores = cosine_similarity(
			vectors[0:1],
			vectors[1:]
		)[0]

		best = int(scores.argmax())

		if scores[best] < self.threshold:

			return None

		return self._decisions[best]

	def ask(self, request):

		decision = self.match_question(
			request.question
		)

		if (
			decision is None
			or not decision.clarification_available
		):

			response = ClarificationResponse(
				decision_id=request.decision_id,
				answered=False,
				response=(
					"Please formulate a more specific "
					"question, or the information is unavailable."
				),
				cost=1.0
			)

		else:

			response = ClarificationResponse(
				decision_id=request.decision_id,
				answered=True,
				response=decision.stakeholder_response,
				authorized_alternative=None,
				evidence_id=(
					f"STAKEHOLDER-{len(self.history) + 1}"
				),
				cost=1.0
			)

		self.history.append({
			"request": request.model_dump(mode="json"),
			"response": response.model_dump(mode="json"),
			"reference_decision_id": (
				decision.id
				if decision is not None
				else None
			)
		})

		return response