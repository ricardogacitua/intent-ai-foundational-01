
import ast
import json

from pathlib import Path

from framework.intention_extractor import IntentionExtractor


class SoftwareGenerator:

	def __init__(self, client):

		self.client = client

	def generate(self, specification, output_directory):

		output_directory = Path(output_directory)

		output_directory.mkdir(
			parents=True,
			exist_ok=True
		)

		prompt = f"""
You are a software development agent.

Implement the following task in Python.

SPECIFICATION:
{json.dumps(specification, indent=2)}

Requirements:

- Use only the supplied information.
- Preserve the documented public function interfaces.
- Do not access external files or networks.
- Do not generate acceptance tests.
- Record consequential implementation decisions.
- Record unresolved or deferred behavior.
- Follow any explicit generation policy in the specification.

Return only JSON:

{{
	"code": "complete Python source code",
	"decisions": [
		{{
			"description": "decision description",
			"selected_alternative": "selected behavior",
			"rationale": "supporting evidence"
		}}
	],
	"deferred": []
}}
"""

		response = self.client.complete(prompt)

		data = IntentionExtractor.parse_response(response)

		code = data["code"]

		# Syntax validation only.
		ast.parse(code)

		code_path = output_directory / "solution.py"

		code_path.write_text(
			code,
			encoding="utf-8"
		)

		trace = {

			"decisions": data.get("decisions", []),

			"deferred": data.get("deferred", [])
		}

		trace_path = output_directory / "decision_trace.json"

		trace_path.write_text(
			json.dumps(trace, indent=2),
			encoding="utf-8"
		)

		specification_path = (
			output_directory / "specification.json"
		)

		specification_path.write_text(
			json.dumps(specification, indent=2),
			encoding="utf-8"
		)

		return {

			"code_path": str(code_path),

			"trace_path": str(trace_path),

			"specification_path": str(specification_path),

			"status": "generated"
		}
