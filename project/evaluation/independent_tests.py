
import json
import subprocess
import tempfile
import shutil

from pathlib import Path


TEST_RUNNER = """
import json
import importlib.util

from pathlib import Path

spec = importlib.util.spec_from_file_location(
	"solution",
	"/app/solution.py"
)

module = importlib.util.module_from_spec(spec)

spec.loader.exec_module(module)

test = json.loads(
	Path("/app/test.json").read_text()
)

function = getattr(
	module,
	test["function_name"]
)

actual = function(**test["arguments"])

result = {
	"passed": (
		type(actual) is type(test["expected"])
		and actual == test["expected"]
	),
	"actual": actual
}

print(json.dumps(result))
"""


class IndependentTestEvaluator:

	def __init__(
		self,
		image="python:3.11-slim",
		timeout=15
	):

		self.image = image
		self.timeout = timeout

	def execute_test(self, code_path, criterion):

		with tempfile.TemporaryDirectory() as directory:

			directory = Path(directory)

			shutil.copyfile(
				code_path,
				directory / "solution.py"
			)

			# Expected results remain outside the container.
			test_input = {
				"function_name": criterion.function_name,
				"arguments": criterion.arguments
			}

			(directory / "test.json").write_text(
				json.dumps(test_input),
				encoding="utf-8"
			)

			runner = TEST_RUNNER.replace(
				'''result = {
	"passed": (
		type(actual) is type(test["expected"])
		and actual == test["expected"]
	),
	"actual": actual
}''',
				'result = {"actual": actual}'
			)

			(directory / "runner.py").write_text(
				runner,
				encoding="utf-8"
			)

			command = [

				"docker", "run", "--rm",

				"--network", "none",

				"--read-only",

				"--memory", "128m",

				"--cpus", "0.5",

				"--pids-limit", "32",

				"--cap-drop", "ALL",

				"--security-opt",
				"no-new-privileges",

				"--user", "65534:65534",

				"--mount",
				f"type=bind,source={directory.resolve()},"
				"target=/app,readonly",

				self.image,

				"python", "-I", "-B", "/app/runner.py"
			]

			# Permit the unprivileged container user
			# to read the temporary directory.
			directory.chmod(0o755)

			for path in directory.iterdir():
				path.chmod(0o644)

			try:

				result = subprocess.run(

					command,

					capture_output=True,

					text=True,

					timeout=self.timeout
				)

				if result.returncode != 0:

					return {
						"passed": False,
						"status": "execution_error",
						"error": result.stderr[-2000:]
					}

				output = json.loads(
					result.stdout.strip().splitlines()[-1]
				)

				actual = output["actual"]

				passed = (
					type(actual) is type(criterion.expected)
					and actual == criterion.expected
				)

				return {

					"passed": passed,

					"status": "completed",

					"actual": actual
				}

			except subprocess.TimeoutExpired:

				return {
					"passed": False,
					"status": "timeout"
				}

			except (
				json.JSONDecodeError,
				KeyError
			) as error:

				return {
					"passed": False,
					"status": "invalid_output",
					"error": str(error)
				}

	def evaluate(self, code_path, reference):

		details = {}

		for criterion in reference.acceptance_tests:

			details[criterion.id] = self.execute_test(
				code_path,
				criterion
			)

		results = {

			test_id: result["passed"]

			for test_id, result in details.items()
		}

		return {

			"acceptance_results": results,

			"details": details,

			"total_tests": len(results),

			"passed_tests": sum(results.values()),

			"pass_rate": (
				sum(results.values()) / len(results)
				if results else None
			)
		}
