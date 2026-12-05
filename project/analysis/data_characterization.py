from collections import Counter
from pathlib import Path

import pandas as pd

from benchmark.loader import BenchmarkLoader
from benchmark.validator import BenchmarkValidator


class DataCharacterization:

	def __init__(self, benchmark_root="benchmark"):

		self.loader = BenchmarkLoader(
			benchmark_root
		)

		self.validator = BenchmarkValidator()

	def characterize_task(self, task):

		reference = task.reference

		total_weight = sum(
			intention.weight
			for intention in reference.intentions
		)

		if total_weight <= 0:

			raise ValueError(
				"Total intention weight must be positive."
			)

		completeness = sum(
			intention.weight
			* intention.initially_communicated
			for intention in reference.intentions
		) / total_weight

		intention_types = Counter(
			intention.intention_type.value
			for intention in reference.intentions
		)

		gap_types = Counter(
			gap.gap_type.value
			for gap in reference.gaps
		)

		authorities = Counter(
			decision.authority.value
			for decision in reference.decisions
		)

		result = {
			"task_id": task.public.id,
			"title": task.public.title,
			"domain": task.public.domain,

			"requirement_words": len(
				task.public.initial_requirements.split()
			),

			"intentions": len(reference.intentions),

			"decisions": len(reference.decisions),

			"gaps": len(reference.gaps),

			"acceptance_tests": len(
				reference.acceptance_tests
			),

			"mandatory_intentions": sum(
				intention.mandatory
				for intention in reference.intentions
			),

			"total_intention_weight": total_weight,

			"initial_completeness": completeness,

			"initial_incompleteness": 1 - completeness,

			"mean_alternatives_per_decision": (
				sum(
					len(decision.alternatives)
					for decision in reference.decisions
				) / len(reference.decisions)
				if reference.decisions
				else 0
			)
		}

		for key, value in intention_types.items():

			result[f"intention_{key}"] = value

		for key, value in gap_types.items():

			result[f"gap_{key}"] = value

		for key, value in authorities.items():

			result[f"authority_{key}"] = value

		return result

	def characterize_benchmark(self):

		rows = []

		for task_id in self.loader.list_tasks():

			task = self.loader.load_task(task_id)

			self.validator.assert_valid(task)

			rows.append(
				self.characterize_task(task)
			)

		return pd.DataFrame(rows).fillna(0)

	def export(
		self,
		output="results/benchmark_characterization.csv"
	):

		data = self.characterize_benchmark()

		path = Path(output)

		path.parent.mkdir(
			parents=True,
			exist_ok=True
		)

		data.to_csv(
			path,
			index=False
		)

		return data


if __name__ == "__main__":

	characterization = DataCharacterization()

	data = characterization.export()

	print(data.to_string(index=False))