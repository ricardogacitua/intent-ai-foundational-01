python3 - <<'PY'
import json
import hashlib
import importlib.util
import sys
from pathlib import Path

BASE = Path.home() / "intent-ai-experiments"
EP003 = BASE / "EP003"

ENGINE = (
	EP003 / "orchestration"
	/ "detection_engine_v1_0_0.py"
)

REPORT = (
	EP003 / "analysis"
	/ "EP003_detection_engine_validation_v1.0.0.json"
)

EXPECTED = {
	"experimental_protocol/EP003_detection_treatment_design_v1.0.0.json":
		"41421a4736d0f466bf6bf5215d2554a61963153d2c83624aa4d721c34a90102b",
	"detection/EP003_detection_output_schema_v1.0.0.json":
		"7d2645aed8b6ce2e256f1f902cf8a710ea86450294c8c051b377a23db4a59108",
	"detection/EP003_icim_schema_v1.0.0.json":
		"abfeac55e9e071aaa1076e1879b83a0fb256f53b6c47a7eb54e360e27e34b659",
	"detection/validate_icim_v1_0_0.py":
		"e94e15d211caa686b79732ef8a7ee5f15da8e1a1e449f401aac0f1f8ba34424d",
	"detection/EP003_GD1_output_schema_v1.0.0.json":
		"55ac9eb818ce9b80635a9d3ed7a0365a341afc4f0e20cc307fccf08234c53911",
	"treatments/prompts/EP003_common_detection_instructions_v1.0.0.txt":
		"e8489da56230cb7594e1c8ffca73f179f02d844d1374761d0e2c40bdb33d8cd6",
	"treatments/prompts/EP003_GD0_prompt_v1.0.0.txt":
		"4af9c33206c149fd8d458454ae19dadb5357507abd5dae8e89c8dfdc20326911",
	"treatments/prompts/EP003_GD1_prompt_v1.0.0.txt":
		"01fa931b7a6aa9fce6672dcbec2bb7f7b70dfa0880735b9709183bc28c130bf9"
}

PUBLIC_EXPECTED = {
	"initial_requirements.json":
		"ed4f230e1ff40dd641d36d22c577ba68de44a6f4d918700d74e9c773768b9109",
	"input_domain.json":
		"9d20f26549277193f18c5cbbcec0e0820538390be04764afae8f5ee2656126c3",
	"public_interface.json":
		"8863c749a7a0f18916f69feb2a3d9a917f46cd4c7b1a25ad22c3a2d4e54073e4"
}

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def preserve(path, content):
	path.parent.mkdir(parents=True, exist_ok=True)

	if path.exists():
		assert path.read_text(encoding="utf-8") == content, (
			f"Existing artefact differs: {path}"
		)
		return "EXISTING_RECORD_VERIFIED"

	with path.open("x", encoding="utf-8") as f:
		f.write(content)

	return "NEW_RECORD_CREATED"

# 1. Verify upstream implementation artefacts.

for relative, checksum in EXPECTED.items():
	assert sha256(EP003 / relative) == checksum, relative

# 2. Construct the provider-independent engine.

source = r'''import json
import hashlib
import importlib.util
import re
import time

from pathlib import Path
from string import Template
from datetime import datetime, timezone
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]

PUBLIC = ROOT / "benchmarks/B001/v3/public"
PROMPTS = ROOT / "treatments/prompts"
DETECTION = ROOT / "detection"

PUBLIC_CHECKSUMS = __PUBLIC_CHECKSUMS__

IMPLEMENTATION_CHECKSUMS = __IMPLEMENTATION_CHECKSUMS__

ENGINE_VERSION = "1.0.0"


def sha256_bytes(content):
	return hashlib.sha256(content).hexdigest()


def sha256_file(path):
	return sha256_bytes(path.read_bytes())


def utc_now():
	return datetime.now(timezone.utc).isoformat()


def reject_duplicate_keys(pairs):
	result = {}

	for key, value in pairs:
		if key in result:
			raise ValueError(
				f"Duplicate JSON property: {key}"
			)

		result[key] = value

	return result


def reject_nonfinite(value):
	raise ValueError(
		f"Non-finite JSON number: {value}"
	)


def strict_json(text):
	return json.loads(
		text,
		object_pairs_hook=reject_duplicate_keys,
		parse_constant=reject_nonfinite
	)


def load_json(path):
	return strict_json(
		path.read_text(encoding="utf-8")
	)


def write_json(path, content):
	with path.open("x", encoding="utf-8") as f:
		json.dump(
			content,
			f,
			indent=2,
			ensure_ascii=False,
			allow_nan=False
		)


def verify_implementation():
	for relative, expected in IMPLEMENTATION_CHECKSUMS.items():
		path = ROOT / relative

		if sha256_file(path) != expected:
			raise ValueError(
				f"Implementation checksum mismatch: {relative}"
			)


def load_public_inputs():
	inputs = {}

	for filename, expected in PUBLIC_CHECKSUMS.items():
		path = PUBLIC / filename

		if path.is_symlink():
			raise ValueError(
				f"Symbolic link prohibited: {filename}"
			)

		if path.resolve().parent != PUBLIC.resolve():
			raise ValueError(
				f"Unexpected public input path: {filename}"
			)

		content = path.read_bytes()

		if sha256_bytes(content) != expected:
			raise ValueError(
				f"Public checksum mismatch: {filename}"
			)

		inputs[filename] = strict_json(
			content.decode("utf-8")
		)

	return inputs


def render_prompt(treatment, session_id, public_inputs):
	if treatment not in {"GD0", "GD1"}:
		raise ValueError("Unknown treatment")

	common = (
		PROMPTS
		/ "EP003_common_detection_instructions_v1.0.0.txt"
	).read_text(encoding="utf-8")

	template = Template(
		(
			PROMPTS
			/ f"EP003_{treatment}_prompt_v1.0.0.txt"
		).read_text(encoding="utf-8")
	)

	arguments = {
		"common_instructions": common,
		"session_id": session_id,
		"public_inputs": json.dumps(
			public_inputs,
			indent=2,
			ensure_ascii=False
		)
	}

	if treatment == "GD0":
		schema = load_json(
			DETECTION
			/ "EP003_detection_output_schema_v1.0.0.json"
		)

		arguments["detection_schema"] = json.dumps(
			schema, indent=2, ensure_ascii=False
		)

	else:
		schema = load_json(
			DETECTION
			/ "EP003_GD1_output_schema_v1.0.0.json"
		)

		arguments["combined_schema"] = json.dumps(
			schema, indent=2, ensure_ascii=False
		)

	return template.substitute(**arguments)


def resolve_pointer(document, pointer):
	if pointer == "":
		return document

	if not pointer.startswith("/"):
		raise ValueError("Invalid JSON Pointer")

	current = document

	for token in pointer[1:].split("/"):
		if re.search(r"~(?![01])", token):
			raise ValueError(
				"Invalid JSON Pointer escape"
			)

		token = token.replace("~1", "/").replace("~0", "~")

		if isinstance(current, dict):
			current = current[token]

		elif isinstance(current, list):
			if not re.fullmatch(
				r"0|[1-9][0-9]*", token
			):
				raise ValueError(
					"Invalid array index"
				)

			current = current[int(token)]

		else:
			raise ValueError(
				"Pointer traverses scalar value"
			)

	return current


def validate_evidence_location(record, public_inputs):
	filename = record["source_file"]
	pointer = record["location"]

	if filename not in public_inputs:
		return f"NON_PUBLIC_SOURCE: {filename}"

	try:
		resolve_pointer(
			public_inputs[filename],
			pointer
		)

	except (KeyError, IndexError, ValueError, TypeError):
		return (
			f"INVALID_EVIDENCE_LOCATION: "
			f"{filename}:{pointer}"
		)

	return None


def load_icim_validator():
	path = DETECTION / "validate_icim_v1_0_0.py"

	spec = importlib.util.spec_from_file_location(
		"ep003_icim_validator", path
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module.validate_icim


def validate_output(
	output,
	treatment,
	session_id,
	public_inputs
):
	errors = []

	if treatment == "GD0":
		schema_name = (
			"EP003_detection_output_schema_v1.0.0.json"
		)

	elif treatment == "GD1":
		schema_name = (
			"EP003_GD1_output_schema_v1.0.0.json"
		)

	else:
		return ["UNKNOWN_TREATMENT"]

	schema = load_json(DETECTION / schema_name)

	validator = Draft202012Validator(schema)

	errors.extend(
		f"SCHEMA: {error.json_path}: {error.message}"
		for error in validator.iter_errors(output)
	)

	if errors:
		return errors

	if treatment == "GD1":
		icim = output["icim"]
		detection = output["detection"]

		errors.extend(
			load_icim_validator()(icim)
		)

		if icim["session_id"] != session_id:
			errors.append(
				"ICIM_SESSION_IDENTIFIER_MISMATCH"
			)

		intention_ids = {
			item["id"]
			for item in icim["intentions"]
		}

		for gap in detection["detected_gaps"]:
			for intention in gap["affected_intentions"]:
				if re.fullmatch(
					r"V[0-9]{3,}", intention
				):
					if intention not in intention_ids:
						errors.append(
							f"UNKNOWN_ICIM_INTENTION: "
							f"{intention}"
						)

		for evidence in icim["contextual_knowledge"]:
			error = validate_evidence_location(
				evidence, public_inputs
			)

			if error:
				errors.append(error)

	else:
		detection = output

	if detection["session_id"] != session_id:
		errors.append(
			"DETECTION_SESSION_IDENTIFIER_MISMATCH"
		)

	if detection["treatment"] != treatment:
		errors.append("TREATMENT_MISMATCH")

	for collection, identifier in [
		("detected_gaps", "detected_gap_id"),
		("delegated_decisions", "local_decision_id")
	]:
		records = detection[collection]

		ids = [
			record[identifier]
			for record in records
		]

		if len(ids) != len(set(ids)):
			errors.append(
				f"DUPLICATE_IDENTIFIER: {collection}"
			)

		for record in records:
			for evidence in record["public_evidence"]:
				error = validate_evidence_location(
					evidence, public_inputs
				)

				if error:
					errors.append(error)

	return errors


def parse_and_validate(
	raw_response,
	treatment,
	session_id,
	public_inputs
):
	try:
		output = strict_json(raw_response)

	except (ValueError, TypeError) as exc:
		return {
			"status": "INVALID_JSON",
			"output": None,
			"errors": [str(exc)]
		}

	errors = validate_output(
		output,
		treatment,
		session_id,
		public_inputs
	)

	return {
		"status": (
			"VALID_OUTPUT"
			if not errors
			else "INVALID_OUTPUT"
		),
		"output": output,
		"errors": errors
	}


class SyntheticProvider:
	"""
	Offline fixture provider.

	No network access or external API invocation
	is implemented.
	"""

	def __init__(self, response):
		self.response = response
		self.invocations = 0

	def invoke(self, prompt):
		self.invocations += 1

		return {
			"raw_response": self.response,
			"provider": "SYNTHETIC",
			"model": "OFFLINE_FIXTURE",
			"finish_reason": "synthetic",
			"usage": {
				"input_tokens": None,
				"output_tokens": None,
				"reasoning_tokens": None
			},
			"monetary_cost": None
		}


def execute_offline(
	treatment,
	session_id,
	provider,
	output_directory
):
	if type(provider) is not SyntheticProvider:
		raise PermissionError(
			"Live provider execution is not authorised"
		)

	if not re.fullmatch(
		r"[A-Za-z0-9_-]+", session_id
	):
		raise ValueError("Invalid session identifier")

	verify_implementation()

	public_inputs = load_public_inputs()

	prompt = render_prompt(
		treatment,
		session_id,
		public_inputs
	)

	output_directory = Path(output_directory)

	output_directory.mkdir(
		parents=True,
		exist_ok=False
	)

	request_path = (
		output_directory / "request.txt"
	)

	with request_path.open("x", encoding="utf-8") as f:
		f.write(prompt)

	write_json(
		output_directory / "request_metadata.json",
		{
			"engine_version": ENGINE_VERSION,
			"session_id": session_id,
			"treatment": treatment,
			"execution_mode": "OFFLINE_SYNTHETIC",
			"public_input_checksums": PUBLIC_CHECKSUMS,
			"request_sha256": sha256_file(request_path),
			"created_utc": utc_now()
		}
	)

	started = time.perf_counter()

	try:
		response = provider.invoke(prompt)

	except Exception as exc:
		failure = {
			"session_id": session_id,
			"treatment": treatment,
			"status": "PROVIDER_ERROR",
			"error": str(exc),
			"elapsed_seconds": (
				time.perf_counter() - started
			),
			"external_api_calls": 0
		}

		write_json(
			output_directory / "execution_report.json",
			failure
		)

		return failure

	elapsed = time.perf_counter() - started

	raw_path = (
		output_directory / "raw_response.txt"
	)

	with raw_path.open("x", encoding="utf-8") as f:
		f.write(response["raw_response"])

	result = parse_and_validate(
		response["raw_response"],
		treatment,
		session_id,
		public_inputs
	)

	if result["status"] == "VALID_OUTPUT":
		output = result["output"]

		if treatment == "GD1":
			write_json(
				output_directory / "icim.json",
				output["icim"]
			)

			detection = output["detection"]

		else:
			detection = output

		write_json(
			output_directory / "detection.json",
			detection
		)

	report = {
		"engine_version": ENGINE_VERSION,
		"session_id": session_id,
		"treatment": treatment,
		"execution_mode": "OFFLINE_SYNTHETIC",
		"status": result["status"],
		"validation_errors": result["errors"],
		"provider": response["provider"],
		"model": response["model"],
		"finish_reason": response["finish_reason"],
		"usage": response["usage"],
		"monetary_cost": response["monetary_cost"],
		"elapsed_seconds": elapsed,
		"provider_invocations": 1,
		"external_api_calls": 0,
		"raw_response_sha256": sha256_file(raw_path),
		"request_sha256": sha256_file(request_path),
		"semantic_validation": False,
		"experimental_session": False,
		"completed_utc": utc_now()
	}

	write_json(
		output_directory / "execution_report.json",
		report
	)

	return report
'''

source = source.replace(
	"__PUBLIC_CHECKSUMS__",
	repr(PUBLIC_EXPECTED)
)

source = source.replace(
	"__IMPLEMENTATION_CHECKSUMS__",
	repr(EXPECTED)
)

# 3. Verify Python syntax before preservation.

compile(
	source,
	str(ENGINE),
	"exec"
)

engine_status = preserve(ENGINE, source)

# 4. Load the engine without creating bytecode files.

sys.dont_write_bytecode = True

spec = importlib.util.spec_from_file_location(
	"ep003_detection_engine", ENGINE
)

module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

# 5. Verify implementation and public inputs.

module.verify_implementation()

public = module.load_public_inputs()

assert set(public) == set(PUBLIC_EXPECTED)

# 6. Run basic offline smoke tests.

tests = []

def check(name, condition):
	assert condition, name
	tests.append(name)

check(
	"Public input allowlist",
	len(public) == 3
)

for treatment in ["GD0", "GD1"]:
	prompt = module.render_prompt(
		treatment,
		f"{treatment}_SMOKE_TEST",
		public
	)

	check(
		f"{treatment} prompt rendering",
		f"{treatment}_SMOKE_TEST" in prompt
	)

	check(
		f"{treatment} public inputs included",
		all(name in prompt for name in public)
	)

check(
	"JSON Pointer object resolution",
	module.resolve_pointer(
		{"example": {"value": 42}},
		"/example/value"
	) == 42
)

check(
	"JSON Pointer array resolution",
	module.resolve_pointer(
		{"example": [10, 20]},
		"/example/1"
	) == 20
)

check(
	"JSON Pointer escaped token resolution",
	module.resolve_pointer(
		{"a/b": {"c~d": 42}},
		"/a~1b/c~0d"
	) == 42
)

invalid = module.parse_and_validate(
	"not JSON",
	"GD0",
	"SMOKE_TEST",
	public
)

check(
	"Invalid JSON rejected",
	invalid["status"] == "INVALID_JSON"
)

invalid = module.parse_and_validate(
	'{"x":1,"x":2}',
	"GD0",
	"SMOKE_TEST",
	public
)

check(
	"Duplicate JSON properties rejected",
	invalid["status"] == "INVALID_JSON"
)

invalid = module.parse_and_validate(
	'{"x":NaN}',
	"GD0",
	"SMOKE_TEST",
	public
)

check(
	"Non-finite JSON numbers rejected",
	invalid["status"] == "INVALID_JSON"
)

empty_detection = {
	"schema_version": "1.0.0",
	"session_id": "SMOKE_TEST",
	"treatment": "GD0",
	"detected_gaps": [],
	"delegated_decisions": []
}

valid = module.parse_and_validate(
	json.dumps(empty_detection),
	"GD0",
	"SMOKE_TEST",
	public
)

check(
	"Valid empty detection accepted",
	valid["status"] == "VALID_OUTPUT"
)

invalid = module.parse_and_validate(
	json.dumps(empty_detection),
	"GD0",
	"OTHER_SESSION",
	public
)

check(
	"Session identifier mismatch rejected",
	invalid["status"] == "INVALID_OUTPUT"
)

check(
	"Invalid evidence location rejected",
	module.validate_evidence_location(
		{
			"source_file": "initial_requirements.json",
			"location": "/__nonexistent_test_field__"
		},
		public
	) is not None
)

assert len(tests) == 14

# 7. Preserve validation evidence.

report = {
	"project": "INTENT-AI",
	"experiment": "EP003",
	"step": "EP003.8.6",
	"engine_version": "1.0.0",
	"status": "SMOKE_TESTS_PASSED",
	"engine_sha256": sha256(ENGINE),
	"implementation_checksums": EXPECTED,
	"public_input_checksums": PUBLIC_EXPECTED,
	"supported_treatments": ["GD0", "GD1"],
	"tests_passed": len(tests),
	"tests": tests,
	"live_provider_enabled": False,
	"full_execution_validation": False,
	"semantic_validation": False,
	"reference_frozen": False,
	"protocol_frozen": False,
	"campaign_authorised": False,
	"api_calls": 0,
	"experimental_sessions": 0,
	"limitations": [
		"Only offline synthetic provider implemented.",
		"Full session persistence tests deferred to EP003.8.7.",
		"Evidence location validity does not establish semantic relevance.",
		"Provider retry and timeout policies remain unspecified.",
		"Computational budgets remain unspecified.",
		"Hidden reference isolation requires runtime safeguards before live execution."
	]
}

report_status = preserve(
	REPORT,
	json.dumps(
		report,
		indent=2,
		ensure_ascii=False
	)
)

# 8. Report completion.

print("=" * 60)
print("EP003.8.6 — COMMON DETECTION EXECUTION ENGINE")
print("=" * 60)

print("Upstream implementation checksums: VERIFIED")
print("Public input checksums: VERIFIED")
print("Public input files:", len(public))
print("Supported treatments: GD0, GD1")
print("Python syntax validation: PASSED")
print("Prompt rendering: PASSED")
print("Strict JSON parsing: ENABLED")
print("JSON Pointer validation: ENABLED")
print("Identifier validation: ENABLED")
print("ICIM validator integration: ENABLED")
print("Raw response preservation: IMPLEMENTED")
print("Execution metadata preservation: IMPLEMENTED")
print("Synthetic provider: IMPLEMENTED")
print("Smoke tests passed:", len(tests))
print()

print("Execution engine:", ENGINE)
print("Preservation:", engine_status)
print("SHA-256:", sha256(ENGINE))
print()

print("Validation report:", REPORT)
print("Preservation:", report_status)
print("SHA-256:", sha256(REPORT))
print()

print("Live provider enabled: False")
print("Full execution validation: PENDING")
print("Hidden reference loaded: False")
print("Semantic validation: NOT PERFORMED")
print("Reference frozen: False")
print("Protocol frozen: False")
print("Campaign authorised: False")
print("Original EP002 files modified: 0")
print("Existing evidence overwritten: 0")
print("New API calls: 0")
print("Experiments executed: 0")
print("=" * 60)
PY