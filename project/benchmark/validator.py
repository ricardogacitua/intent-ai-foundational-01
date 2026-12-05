
from benchmark.schema import BenchmarkTask


class BenchmarkValidator:

	def validate(self, task: BenchmarkTask):

		reference = task.reference

		errors = []

		collections = [
			reference.intentions,
			reference.decisions,
			reference.gaps,
			reference.acceptance_tests
		]

		for collection in collections:

			ids = [item.id for item in collection]

			if len(ids) != len(set(ids)):
				errors.append(
					"Duplicate identifiers."
				)

		intention_ids = {
			i.id for i in reference.intentions
		}

		test_ids = {
			t.id for t in reference.acceptance_tests
		}

		decision_ids = {
			d.id for d in reference.decisions
		}

		decisions = {
			d.id: d for d in reference.decisions
		}

		for intention in reference.intentions:

			if not intention.acceptance_ids:
				errors.append(
					f"No tests for {intention.id}"
				)

			for test_id in intention.acceptance_ids:

				if test_id not in test_ids:

					errors.append(
						f"Unknown test {test_id}"
					)

		for decision in reference.decisions:

			for intention_id in (
				decision.affected_intentions
			):

				if intention_id not in intention_ids:

					errors.append(
						f"Unknown intention {intention_id}"
					)

		for gap in reference.gaps:

			if gap.decision_id is not None:

				if gap.decision_id not in decision_ids:

					errors.append(
						f"Unknown decision {gap.decision_id}"
					)

			for intention_id in gap.affected_intentions:

				if intention_id not in intention_ids:

					errors.append(
						f"Invalid gap intention {intention_id}"
					)

		for loss in reference.consequences:

			decision = decisions.get(loss.decision_id)

			if decision is None:

				errors.append(
					"Consequence references unknown decision."
				)

				continue

			if loss.selected_alternative not in (
				decision.alternatives
			):

				errors.append("Invalid loss alternative.")

			if loss.preferred_alternative not in (
				decision.alternatives
			):

				errors.append("Invalid reference alternative.")

		if not reference.intentions:

			errors.append("Empty reference intention set.")

		return errors

	def assert_valid(self, task):

		errors = self.validate(task)

		if errors:

			raise ValueError(
				"\n".join(errors)
			)

		return True
