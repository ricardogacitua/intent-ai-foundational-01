
import argparse
import hashlib
import importlib.util
import json
import os
import sys
import time
import urllib.request
import urllib.error

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

PLAN = ROOT / "experimental_protocol/EP003_campaign_plan_v1.0.0.json"

FREEZE = (
	ROOT / "experimental_protocol"
	/ "EP003_protocol_freeze_v1.0.0.json"
)

AUTHORISATION = (
	ROOT / "experimental_protocol"
	/ "EP003_campaign_authorisation_v1.0.0.json"
)

ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

PINNED_FILES = {'orchestration/detection_engine_v1_0_0.py': '7b205978b4bd637bb3c7c592973cdb795055c6782959a70c179f1381a54de9f0', 'evaluation/EP003_integrated_evaluation_v1_1_0.py': 'f98fbb80162d7f2adf05803615315b7098c8439b5c4ab76bda4fecbdd0612294', 'analysis/EP003_integrated_evaluation_validation_v1.1.0.json': 'bc2e0cbbf30cce318fc49d8523561318b77e6ea79406cf3db7282eed1e8918e1', 'experimental_protocol/EP003_delegation_methodology_approval_v1.0.0.json': 'a8b6b11ef54e690ceee68a04f4d31072fc139fb44170315bfb849245e8289b61', 'experimental_protocol/EP003_semantic_matching_protocol_v1.0.0.json': 'ed757f9462b9cf66d9f3102601c1bbc54b0280fb039ef44d52e61a13251bc616', 'experimental_protocol/EP003_semantic_reference_approval_v1.0.0.json': '94dc3231f40584df07992467ac913b4da29d31c6dac92df0661a7d9be29c0f6d'}

def require(condition, message):
	if not condition:
		raise ValueError(message)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def now():
	return datetime.now(timezone.utc).isoformat()

def serialise(value):
	return json.dumps(
		value, indent=2, sort_keys=True,
		ensure_ascii=False, allow_nan=False
	)

def load_json(path):
	return json.loads(path.read_text(encoding="utf-8"))

def write_text(path, value):
	with path.open("x", encoding="utf-8") as f:
		f.write(value)

def write_json(path, value):
	write_text(path, serialise(value))

def verify_dependencies():
	for relative, expected in PINNED_FILES.items():
		require(
			sha256(ROOT / relative) == expected,
			"Dependency checksum mismatch: " + relative
		)

def load_detection_engine():
	sys.dont_write_bytecode = True

	path = ROOT / "orchestration/detection_engine_v1_0_0.py"

	spec = importlib.util.spec_from_file_location(
		"ep003_detection_engine", path
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	return module

def validate_plan(plan):
	require(plan["provider"] == "Groq", "Unexpected provider")
	require(
		plan["model"] == "openai/gpt-oss-120b",
		"Unexpected model"
	)

	schedule = plan["schedule"]

	require(len(schedule) == 20, "Unexpected campaign size")

	ids = [s["session_id"] for s in schedule]

	require(len(set(ids)) == 20, "Duplicate session identifier")

	require(
		[s["execution_order"] for s in schedule]
		== list(range(1, 21)),
		"Invalid execution ordering"
	)

	for treatment in ["GD0", "GD1"]:
		require(
			sum(s["treatment"] == treatment for s in schedule) == 10,
			"Unbalanced treatment allocation"
		)

	for block in range(1, 11):
		rows = [s for s in schedule if s["block"] == block]

		require(
			len(rows) == 2
			and {s["treatment"] for s in rows} == {"GD0", "GD1"},
			"Invalid experimental block"
		)

	require(
		plan["automatic_retries"] == 0,
		"Unexpected retry policy"
	)

	require(
		plan["hidden_reference_in_detection_request"] is False,
		"Hidden reference disclosure"
	)

def verify_authorisation():
	require(FREEZE.is_file(), "Protocol freeze record missing")

	require(
		AUTHORISATION.is_file(),
		"Explicit campaign authorisation missing"
	)

	freeze = load_json(FREEZE)
	approval = load_json(AUTHORISATION)

	require(
		freeze["status"] == "FROZEN",
		"Protocol is not frozen"
	)

	require(
		freeze["reference_frozen"] is True
		and freeze["protocol_frozen"] is True,
		"Incomplete protocol freeze"
	)

	require(
		freeze["campaign_plan_sha256"] == sha256(PLAN),
		"Frozen campaign plan mismatch"
	)

	require(
		freeze["campaign_runner_sha256"]
		== sha256(Path(__file__)),
		"Frozen campaign runner mismatch"
	)

	require(
		freeze["empirical_evaluation_ready"] is True,
		"Empirical evaluation pathway not ready"
	)

	frozen_files = freeze["frozen_files"]

	require(
		isinstance(frozen_files, dict) and bool(frozen_files),
		"Missing frozen file inventory"
	)

	for relative, expected in frozen_files.items():
		path = (ROOT / relative).resolve()

		require(
			path.is_relative_to(ROOT.resolve()),
			"Invalid frozen file path"
		)

		require(
			sha256(path) == expected,
			"Frozen dependency mismatch: " + relative
		)

	require(
		approval["campaign_authorised"] is True,
		"Campaign not authorised"
	)

	require(
		approval["campaign_id"] == "EP003_C001",
		"Campaign authorisation mismatch"
	)

	require(
		approval["protocol_freeze_sha256"] == sha256(FREEZE),
		"Authorisation does not match frozen protocol"
	)

	require(
		approval["campaign_plan_sha256"] == sha256(PLAN),
		"Authorisation does not match campaign plan"
	)

	return {
		"freeze_sha256": sha256(FREEZE),
		"authorisation_sha256": sha256(AUTHORISATION)
	}

def build_payload(plan, prompt):
	return {
		"model": plan["model"],
		"messages": [
			{"role": "user", "content": prompt}
		],
		**plan["generation_parameters"]
	}

def invoke_provider(payload, api_key, timeout):
	request = urllib.request.Request(
		ENDPOINT,
		data=json.dumps(
			payload, ensure_ascii=False,
			allow_nan=False
		).encode("utf-8"),
		headers={
			"Authorization": "Bearer " + api_key,
			"Content-Type": "application/json"
		},
		method="POST"
	)

	# No automatic application-level retry.
	# Do not follow redirects carrying credentials.
	class NoRedirect(urllib.request.HTTPRedirectHandler):
		def redirect_request(self, *args, **kwargs):
			return None

	opener = urllib.request.build_opener(NoRedirect())

	with opener.open(request, timeout=timeout) as response:
		raw = response.read()

		headers = {
			key: value
			for key, value in response.headers.items()
			if key.lower() in {
				"x-request-id",
				"date",
				"retry-after",
				"x-ratelimit-remaining-requests",
				"x-ratelimit-remaining-tokens"
			}
		}

		return raw, response.status, headers

def extract_response(raw, expected_model):
	envelope = json.loads(raw)

	require(
		envelope.get("model") == expected_model,
		"Provider model identity mismatch"
	)

	choices = envelope["choices"]

	require(len(choices) == 1, "Unexpected choice count")

	choice = choices[0]

	require(
		choice.get("finish_reason") == "stop",
		"Incomplete or nonstandard model completion"
	)

	content = choice["message"]["content"]

	require(
		isinstance(content, str) and bool(content.strip()),
		"Empty model response"
	)

	return content, envelope

def manifest(directory):
	files = sorted(
		p for p in directory.rglob("*")
		if p.is_file() and p.name != "SHA256SUMS"
	)

	content = "".join(
		f"{sha256(p)}  {p.relative_to(directory).as_posix()}\n"
		for p in files
	)

	write_text(directory / "SHA256SUMS", content)

def execute_session(
	plan, session, directory, api_key,
	detection_engine, public_inputs, provenance
):
	directory.mkdir(parents=False, exist_ok=False)

	sid = session["session_id"]
	treatment = session["treatment"]

	prompt = detection_engine.render_prompt(
		treatment, sid, public_inputs
	)

	payload = build_payload(plan, prompt)

	write_text(directory / "request.txt", prompt)
	write_json(directory / "provider_request.json", payload)

	metadata = {
		**session,
		"campaign_id": plan["campaign_id"],
		"provider": plan["provider"],
		"model": plan["model"],
		"campaign_plan_sha256": sha256(PLAN),
		"public_input_checksums":
			detection_engine.PUBLIC_CHECKSUMS,
		"request_sha256": sha256(directory / "request.txt"),
		"provider_request_sha256":
			sha256(directory / "provider_request.json"),
		**provenance
	}

	write_json(directory / "request_metadata.json", metadata)

	report = {
		**metadata,
		"started_at": now(),
		"status": "PROVIDER_FAILURE",
		"execution_mode": "LIVE_EMPIRICAL",
		"empirical_session": True,
		"api_invocations_attempted": 0,
		"usage": None,
		"cost": None,
		"cost_status": "NOT_COMPUTED",
		"errors": []
	}

	started = time.monotonic()

	try:
		report["api_invocations_attempted"] = 1

		raw, http_status, headers = invoke_provider(
			payload,
			api_key,
			plan["request_timeout_seconds"]
		)

		with (directory / "provider_response.json").open("xb") as f:
			f.write(raw)

		report["http_status"] = http_status
		report["provider_headers"] = headers

		envelope = json.loads(raw)

		report["usage"] = envelope.get("usage")
		report["provider_response_id"] = envelope.get("id")
		report["returned_model"] = envelope.get("model")

		report["status"] = "INVALID_OUTPUT"

		content, envelope = extract_response(
			raw, plan["model"]
		)

		write_text(directory / "raw_response.txt", content)

		report["raw_response_sha256"] = sha256(
			directory / "raw_response.txt"
		)

		parsed = detection_engine.parse_and_validate(
			content, treatment, sid, public_inputs
		)

		# Existing detection engine returns
		# status, parsed output and validation errors.
		if isinstance(parsed, tuple):
			status, output, errors = parsed
		elif isinstance(parsed, dict):
			status = parsed["status"]
			output = parsed.get("output")
			errors = parsed.get("errors", [])
		else:
			raise ValueError("Unexpected validation interface")

		report["status"] = status
		report["errors"] = errors

		if status == "VALID_OUTPUT":

			if treatment == "GD1":
				write_json(directory / "icim.json", output["icim"])
				detection = output["detection"]
			else:
				detection = output

			write_json(directory / "detection.json", detection)

			report["detection_sha256"] = sha256(
				directory / "detection.json"
			)

	except urllib.error.HTTPError as exc:
		report["status"] = "PROVIDER_FAILURE"
		report["http_status"] = exc.code

		with (directory / "provider_error_body.bin").open("xb") as f:
			f.write(exc.read())

		report["errors"] = ["HTTP_" + str(exc.code)]

	except (urllib.error.URLError, TimeoutError) as exc:
		report["status"] = "PROVIDER_FAILURE"
		report["errors"] = [type(exc).__name__]

	except Exception as exc:
		report["status"] = "EXECUTION_ERROR"

		# Avoid accidentally persisting credentials.
		message = str(exc).replace(api_key, "[REDACTED]")

		report["errors"] = [
			type(exc).__name__ + ": " + message
		]

	report["finished_at"] = now()
	report["elapsed_seconds"] = time.monotonic() - started

	write_json(directory / "execution_report.json", report)
	manifest(directory)

	return report

def run_campaign():
	verify_dependencies()

	plan = load_json(PLAN)
	validate_plan(plan)

	provenance = verify_authorisation()

	api_key = os.environ.get("GROQ_API_KEY")

	require(bool(api_key), "GROQ_API_KEY is not configured")

	detection_engine = load_detection_engine()

	detection_engine.verify_implementation()

	public_inputs = detection_engine.load_public_inputs()

	campaign_directory = (
		ROOT / "runs" / plan["campaign_id"]
	)

	campaign_directory.parent.mkdir(
		parents=True, exist_ok=True
	)

	# Existing campaign directories are never overwritten.
	campaign_directory.mkdir(exist_ok=False)

	write_json(
		campaign_directory / "campaign_plan.json", plan
	)

	reports = []

	for session in plan["schedule"]:

		print(
			"Executing",
			session["execution_order"],
			"/",
			plan["total_sessions"],
			session["session_id"],
			flush=True
		)

		report = execute_session(
			plan,
			session,
			campaign_directory / session["session_id"],
			api_key,
			detection_engine,
			public_inputs,
			provenance
		)

		reports.append(report)

		print("Status:", report["status"], flush=True)

		# Stop on infrastructure errors or rate limiting.
		# Do not silently replace failed sessions.
		if (
			report["status"] == "EXECUTION_ERROR"
			or report.get("http_status") in {401, 403, 429}
		):
			print("Campaign stopped for researcher review.")
			break

		if len(reports) < plan["total_sessions"]:
			time.sleep(
				plan["minimum_request_interval_seconds"]
			)

	completed_ids = {
		report["session_id"] for report in reports
	}

	summary = {
		"campaign_id": plan["campaign_id"],
		"planned_sessions": plan["total_sessions"],
		"attempted_sessions": len(reports),
		"valid_outputs": sum(
			r["status"] == "VALID_OUTPUT"
			for r in reports
		),
		"nonvalid_outputs": sum(
			r["status"] != "VALID_OUTPUT"
			for r in reports
		),
		"unattempted_sessions": [
			s["session_id"] for s in plan["schedule"]
			if s["session_id"] not in completed_ids
		],
		"api_invocations_attempted": sum(
			r["api_invocations_attempted"]
			for r in reports
		),
		"session_reports": reports,
		"semantic_adjudication_completed": False,
		"scientific_metrics_computed": False
	}

	write_json(
		campaign_directory / "campaign_execution_summary.json",
		summary
	)

	manifest(campaign_directory)

	print(serialise(summary))

def main():
	parser = argparse.ArgumentParser()

	parser.add_argument(
		"--execute",
		action="store_true",
		help="Execute an explicitly authorised frozen campaign"
	)

	args = parser.parse_args()

	if not args.execute:
		print("EP003 campaign runner: preparation only")
		print("No API calls performed.")
		return

	run_campaign()

if __name__ == "__main__":
	main()
