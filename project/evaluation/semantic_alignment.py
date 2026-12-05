
import numpy as np

from scipy.optimize import linear_sum_assignment

from sklearn.feature_extraction.text import TfidfVectorizer

from sklearn.metrics.pairwise import cosine_similarity


class SemanticAlignmentEvaluator:

	def __init__(
		self,
		threshold=0.70,
		similarity_function=None
	):

		if not 0 <= threshold <= 1:
			raise ValueError("Invalid threshold.")

		self.threshold = threshold

		self.similarity_function = similarity_function

	def lexical_similarity(self, extracted, reference):

		documents = extracted + reference

		vectorizer = TfidfVectorizer(
			ngram_range=(1, 2)
		)

		vectors = vectorizer.fit_transform(documents)

		return cosine_similarity(

			vectors[:len(extracted)],

			vectors[len(extracted):]
		)

	def similarity_matrix(self, extracted, reference):

		if self.similarity_function is not None:

			return np.array([

				[
					self.similarity_function(a, b)
					for b in reference
				]

				for a in extracted
			])

		return self.lexical_similarity(
			extracted,
			reference
		)

	def evaluate(
		self,
		extracted_intentions,
		reference_intentions
	):

		extracted_intentions = list(
			extracted_intentions
		)

		reference_intentions = list(
			reference_intentions
		)

		if not reference_intentions:

			raise ValueError(
				"Empty reference intention set."
			)

		if not extracted_intentions:

			return {

				"precision": 0.0,
				"recall": 0.0,
				"f1": 0.0,
				"matches": [],
				"unmatched_extracted": [],
				"unmatched_reference": [
					i.id for i in reference_intentions
				]
			}

		extracted = [
			i.description
			for i in extracted_intentions
		]

		reference = [
			i.description
			for i in reference_intentions
		]

		matrix = self.similarity_matrix(
			extracted,
			reference
		)

		if not np.isfinite(matrix).all():
			raise ValueError("Invalid similarity scores.")

		matrix = np.clip(matrix, 0, 1)

		matrix[matrix < self.threshold] = 0

		rows, columns = linear_sum_assignment(
			-matrix
		)

		matches = []

		matched_extracted = set()

		matched_reference = set()

		total_similarity = 0.0

		for row, column in zip(rows, columns):

			score = float(matrix[row, column])

			if score <= 0:
				continue

			extracted_id = extracted_intentions[row].id

			reference_id = reference_intentions[column].id

			matches.append({

				"extracted_id": extracted_id,

				"reference_id": reference_id,

				"similarity": score
			})

			matched_extracted.add(extracted_id)

			matched_reference.add(reference_id)

			total_similarity += score

		precision = (
			total_similarity / len(extracted)
		)

		recall = (
			total_similarity / len(reference)
		)

		f1 = (

			2 * precision * recall
			/ (precision + recall)

			if precision + recall > 0

			else 0.0
		)

		return {

			"precision": precision,

			"recall": recall,

			"f1": f1,

			"matches": matches,

			"unmatched_extracted": [

				i.id for i in extracted_intentions

				if i.id not in matched_extracted
			],

			"unmatched_reference": [

				i.id for i in reference_intentions

				if i.id not in matched_reference
			],

			"method": (
				"custom_similarity"
				if self.similarity_function
				else "tfidf_lexical_proxy"
			)
		}
