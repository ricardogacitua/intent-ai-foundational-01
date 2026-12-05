
import json

from pathlib import Path

from benchmark.schema import (
	PublicTask,
	PrivateReference,
	BenchmarkTask
)


class BenchmarkLoader:

	def __init__(self, root="benchmark"):

		self.root = Path(root)

	def _read(self, directory, task_id):

		path = (
			self.root
			/ directory
			/ f"{task_id}.json"
		)

		return json.loads(
			path.read_text(encoding="utf-8")
		)

	def load_public(self, task_id):

		return PublicTask.model_validate(
			self._read(
				"initial_requirements",
				task_id
			)
		)

	def load_reference(self, task_id):

		return PrivateReference.model_validate({

			"task_id": task_id,

			"intentions": self._read(
				"reference_intentions", task_id
			),

			"decisions": self._read(
				"reference_decisions", task_id
			),

			"gaps": self._read(
				"reference_gaps", task_id
			),

			"consequences": self._read(
				"reference_consequences", task_id
			),

			"acceptance_tests": self._read(
				"acceptance_tests", task_id
			)
		})

	def load_task(self, task_id):

		return BenchmarkTask(
			public=self.load_public(task_id),
			reference=self.load_reference(task_id)
		)

	def list_tasks(self):

		return sorted(
			path.stem
			for path in (
				self.root / "initial_requirements"
			).glob("*.json")
		)
