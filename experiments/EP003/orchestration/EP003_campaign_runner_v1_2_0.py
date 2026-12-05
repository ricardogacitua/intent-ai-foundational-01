
import json
import os
import sys
import time
import getpass
import hashlib
import importlib.util

from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]

PLAN = (
	ROOT / "experimental_protocol"
	/ "EP003_campaign_plan_v1.1.0.json"
)

LEGACY = (
	ROOT / "orchestration"
	/ "EP003_campaign_runner_v1_0_0.py"
)

def require(condition, message):
	if not condition:
		raise ValueError(message)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def load_legacy():
	require(
		sha256(LEGACY) ==
		"db677fe0c1a954e500ccdfc151b9167a7843621bb5fd48a62350954afb6193f3",
		"Original runner checksum mismatch"
	)

	sys.dont_write_bytecode = True

	spec = importlib.util.spec_from_file_location(
		"ep003_legacy_runner", LEGACY
	)

	module = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(module)

	module.PLAN = PLAN


	adapter_path = ROOT / "orchestration/EP003_groq_sdk_adapter_v1_1_0.py"

	require(
		sha256(adapter_path) ==
		"a4eef6c00c9fa99eb747638cecacc44097179acfd1351ff57556701d99e0a2c5",
		"Groq SDK adapter checksum mismatch"
	)

	os.environ.pop("GROQ_BASE_URL", None)

	adapter_spec = importlib.util.spec_from_file_location(
		"ep003_frozen_sdk_adapter", adapter_path
	)

	adapter = importlib.util.module_from_spec(adapter_spec)
	adapter_spec.loader.exec_module(adapter)

	module.invoke_provider = adapter.invoke_provider
	return module

def verify_session(directory, session, provenance):
	manifest = directory / "SHA256SUMS"

	require(manifest.is_file(), "Incomplete session: " + str(directory))

	expected = {}

	for line in manifest.read_text().splitlines():
		digest, relative = line.split("  ", 1)

		require(relative not in expected, "Duplicate manifest entry")

		path = directory / relative

		require(
			path.resolve().is_relative_to(directory.resolve())
			and path.is_file()
			and not path.is_symlink(),
			"Invalid session manifest path"
		)

		require(sha256(path) == digest, "Session checksum mismatch")

		expected[relative] = digest

	actual = {
		p.relative_to(directory).as_posix()
		for p in directory.rglob("*")
		if p.is_file() and p.name != "SHA256SUMS"
	}

	require(actual == set(expected), "Session inventory mismatch")

	report = json.loads(
		(directory / "execution_report.json").read_text()
	)

	require(
		report["session_id"] == session["session_id"]
		and report["treatment"] == session["treatment"],
		"Session identity mismatch"
	)

	require(
		report["campaign_plan_sha256"] == sha256(PLAN),
		"Session plan mismatch"
	)

	for key, value in provenance.items():
		require(report[key] == value, "Session provenance mismatch")

	return report

def verify_authorisation(legacy):
	freeze = legacy.load_json(legacy.FREEZE)
	approval = legacy.load_json(legacy.AUTHORISATION)

	require(freeze["status"] == "FROZEN", "Protocol not frozen")

	require(
		freeze["reference_frozen"] is True
		and freeze["protocol_frozen"] is True
		and freeze["empirical_evaluation_ready"] is True,
		"Incomplete protocol freeze"
	)

	require(
		freeze["campaign_plan_sha256"] == sha256(PLAN),
		"Frozen plan mismatch"
	)

	require(
		freeze["campaign_runner_sha256"] ==
		sha256(Path(__file__)),
		"Frozen runner mismatch"
	)

	for relative, digest in freeze["frozen_files"].items():
		path = (ROOT / relative).resolve()

		require(
			path.is_relative_to(ROOT.resolve())
			and sha256(path) == digest,
			"Frozen dependency mismatch: " + relative
		)

	require(
		approval["campaign_authorised"] is True
		and approval["campaign_id"] == "EP003_C001"
		and approval["protocol_freeze_sha256"] ==
		sha256(legacy.FREEZE)
		and approval["campaign_plan_sha256"] == sha256(PLAN),
		"Campaign authorisation mismatch"
	)

	return {
		"freeze_sha256": sha256(legacy.FREEZE),
		"authorisation_sha256": sha256(legacy.AUTHORISATION)
	}

def run_campaign():
	legacy = load_legacy()
	legacy.verify_dependencies()

	plan = legacy.load_json(PLAN)
	legacy.validate_plan(plan)

	provenance = verify_authorisation(legacy)

	engine = legacy.load_detection_engine()
	engine.verify_implementation()
	public = engine.load_public_inputs()

	api_key = os.environ.get("GROQ_API_KEY")

	if not api_key:
		api_key = getpass.getpass("Groq API key: ")

	require(bool(api_key), "Missing API key")

	directory = ROOT / "runs" / plan["campaign_id"]
	directory.mkdir(parents=True, exist_ok=True)

	# Prevent concurrent campaign executions.
	lock = directory / ".execution_lock"

	with lock.open("x") as f:
		f.write(str(os.getpid()))

	try:
		saved_plan = directory / "campaign_plan.json"

		if saved_plan.exists():
			require(
				legacy.load_json(saved_plan) == plan,
				"Existing campaign plan mismatch"
			)
		else:
			legacy.write_json(saved_plan, plan)

		reports = []
		pending = []

		for session in plan["schedule"]:
			path = directory / session["session_id"]

			if path.exists():
				require(
					not pending,
					"Existing session after an unattempted session"
				)

				reports.append(
					verify_session(path, session, provenance)
				)
			else:
				pending.append(session)

		if reports and pending:
			# Conservative pacing when resuming.
			time.sleep(plan["minimum_request_interval_seconds"])

		for index, session in enumerate(pending):
			print(
				"Executing:", session["session_id"],
				flush=True
			)

			report = legacy.execute_session(
				plan,
				session,
				directory / session["session_id"],
				api_key,
				engine,
				public,
				provenance
			)

			reports.append(report)

			print("Status:", report["status"], flush=True)
			print("Usage:", report.get("usage"), flush=True)

			if (
				report["status"] == "EXECUTION_ERROR"
				or report.get("http_status") in {401, 403, 429}
			):
				print("Campaign paused for researcher review.")
				break

			if index + 1 < len(pending):
				time.sleep(
					plan["minimum_request_interval_seconds"]
				)

		attempted = {r["session_id"] for r in reports}

		summary = {
			"campaign_id": plan["campaign_id"],
			"planned_sessions": 20,
			"attempted_sessions": len(reports),
			"valid_outputs": sum(
				r["status"] == "VALID_OUTPUT" for r in reports
			),
			"nonvalid_outputs": sum(
				r["status"] != "VALID_OUTPUT" for r in reports
			),
			"unattempted_sessions": [
				s["session_id"] for s in plan["schedule"]
				if s["session_id"] not in attempted
			],
			"session_reports": reports,
			"semantic_adjudication_completed": False
		}

		summaries = directory / "summaries"
		summaries.mkdir(exist_ok=True)

		timestamp = datetime.now(timezone.utc).strftime(
			"%Y%m%d_%H%M%S_%f"
		)

		legacy.write_json(
			summaries / (timestamp + ".json"),
			summary
		)

		print(legacy.serialise(summary))

	finally:
		lock.unlink()

if __name__ == "__main__":
	if sys.argv[1:] == ["--execute"]:
		run_campaign()
	else:
		print("Campaign execution requires --execute and authorisation.")
