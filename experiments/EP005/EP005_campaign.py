import os
import json
import time
import random
import hashlib
import urllib.request
import urllib.error

from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

# ============================================================
# INTENT-AI — EP005
# ED3: Controlled interpretation sampling
# Campaign EP005_C001
# ============================================================

ROOT = Path.home() / "intent-ai-experiments"

BENCHMARK = (
	ROOT / "EP002" / "benchmarks" / "B001" / "v3"
)

EXPERIMENT = ROOT / "EP005"

CAMPAIGN = EXPERIMENT / "runs" / "EP005_C001"

MODEL = "openai/gpt-oss-120b"
ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

N = 30
INTERVAL = 90
SEED = 20261202
TEMPERATURE = 0.2
MAX_TOKENS = 2048
TIMEOUT = 300

UNKNOWN = "other_or_unknown"

EXPECTED_REFERENCE_SHA = (
	"12c62086191dbdb8bdfea612f4386c124"
	"b973aaf8b4daa460d60b26fce602da8"
)

# ============================================================
# 1. Utility functions
# ============================================================

def utc():
	return datetime.now(timezone.utc).isoformat()

def load(path):
	return json.loads(path.read_text(encoding="utf-8"))

def save(path, obj):
	path.write_text(
		json.dumps(obj, indent=2, ensure_ascii=False) + "\n",
		encoding="utf-8"
	)

def sha256(path):
	return hashlib.sha256(path.read_bytes()).hexdigest()

def canonical(obj):
	return json.dumps(
		obj,
		sort_keys=True,
		ensure_ascii=False,
		separators=(",", ":")
	)

def digest(obj):
	return hashlib.sha256(
		canonical(obj).encode("utf-8")
	).hexdigest()

def checksums(directory):

	files = sorted(
		p for p in directory.rglob("*")
		if p.is_file() and p.name != "SHA256SUMS"
	)

	(directory / "SHA256SUMS").write_text(
		"".join(
			f"{sha256(p)}  {p.relative_to(directory)}\n"
			for p in files
		),
		encoding="utf-8"
	)

def log(*args):
	print(utc(), *args, flush=True)

# ============================================================
# 2. Preflight checks
# ============================================================

api_key = os.environ.get("GROQ_API_KEY")

if not api_key:
	raise SystemExit(
		"BLOCKED: GROQ_API_KEY is not available "
		"in the current environment."
	)

if CAMPAIGN.exists():
	raise SystemExit(
		f"BLOCKED: Campaign already exists: {CAMPAIGN}. "
		"Existing empirical evidence will not be overwritten."
	)

reference_path = (
	BENCHMARK / "reference" / "reference_decisions.json"
)

assert sha256(reference_path) == EXPECTED_REFERENCE_SHA

reference = load(reference_path)

assert len(reference) == 10

assert {d["id"] for d in reference} == {
	f"D{i:03d}" for i in range(1, 11)
}

primary = [
	d for d in reference
	if d["authority"] != "delegated"
]

delegated = [
	d for d in reference
	if d["authority"] == "delegated"
]

assert len(primary) == 8
assert len(delegated) == 2

assert all(
	len(d["acceptable_alternatives"]) == 1
	for d in primary
)

assert all(
	set(d["acceptable_alternatives"])
	== set(d["alternatives"])
	for d in delegated
)

# ============================================================
# 3. Load public benchmark evidence
# ============================================================

public_names = [
	"initial_requirements.json",
	"public_interface.json",
	"input_domain.json"
]

public = {}

source_hashes = {
	str(reference_path.relative_to(BENCHMARK)):
		sha256(reference_path)
}

for name in public_names:

	path = BENCHMARK / "public" / name

	public[name] = load(path)

	source_hashes[
		str(path.relative_to(BENCHMARK))
	] = sha256(path)

# ============================================================
# 4. Construct fixed candidate catalogue
#
# No acceptable alternatives, hidden intentions,
# consequence scores or reference authority labels
# are included in the provider inputs.
# ============================================================

candidate_catalogue = []

for decision in reference:

	alternatives = list(decision["alternatives"])

	if decision["authority"] != "delegated":
		alternatives.append(UNKNOWN)

	candidate_catalogue.append({
		"decision_id": decision["id"],
		"description": decision["description"],
		"alternatives": alternatives
	})

candidate_lookup = {
	d["decision_id"]: set(d["alternatives"])
	for d in candidate_catalogue
}

assert len(candidate_lookup) == 10

assert all(
	len(d["alternatives"]) == 3
	for d in candidate_catalogue
)

# ============================================================
# 5. Freeze campaign protocol
# ============================================================

protocol = {
	"project": "INTENT-AI",
	"experiment": "EP005",
	"evaluation_dimension": "ED3",
	"campaign": "EP005_C001",
	"benchmark": "B001_v3",
	"created_at": utc(),
	"evaluation_design":
		"FIXED_CANDIDATE_REPEATED_INTERPRETATION",
	"interaction_step": 0,
	"model": MODEL,
	"provider": "Groq",
	"planned_samples": N,
	"decisions_per_sample": 10,
	"planned_decision_observations": N * 10,
	"temperature": TEMPERATURE,
	"top_p": 1.0,
	"max_completion_tokens": MAX_TOKENS,
	"reasoning_effort": "low",
	"stream": False,
	"request_interval_seconds": INTERVAL,
	"timeout_seconds": TIMEOUT,
	"randomisation_seed": SEED,
	"smoothing_lambda": 0.5,
	"smoothing_sensitivity": [0.0, 0.1, 0.5, 1.0],
	"sample_size_sensitivity": [5, 10, 20, 30],
	"non_overlapping_batches": [
		list(range(1, 11)),
		list(range(11, 21)),
		list(range(21, 31))
	],
	"primary_decisions": [
		d["id"] for d in primary
	],
	"delegation_controls": [
		d["id"] for d in delegated
	],
	"scope_sensitivity_exclusions": [
		"D005", "D008"
	],
	"unknown_alternative": UNKNOWN,
	"uniform_baseline": True,
	"candidate_discovery_evaluated": False,
	"automatic_retries": False,
	"replacement_samples": False,
	"stakeholder_clarification": False,
	"reference_outcomes_disclosed": False,
	"candidate_catalogue_sha256":
		digest(candidate_catalogue),
	"source_hashes": source_hashes,
	"reference_catalogue_sha256":
		sha256(reference_path)
}

# ============================================================
# 6. Freeze sampling schedule
# ============================================================

rng = random.Random(SEED)

schedule = []

for index in range(1, N + 1):

	presented = json.loads(
		json.dumps(candidate_catalogue)
	)

	rng.shuffle(presented)

	for decision in presented:
		rng.shuffle(decision["alternatives"])

	schedule.append({
		"sample_id": f"EP005_S{index:03d}",
		"sample_index": index,
		"batch": (index - 1) // 10 + 1,
		"presented_decisions": presented
	})

protocol["sampling_schedule_sha256"] = digest(schedule)

CAMPAIGN.mkdir(parents=True, exist_ok=False)

save(CAMPAIGN / "EP005_protocol.json", protocol)

save(
	CAMPAIGN / "EP005_candidate_catalogue.json",
	candidate_catalogue
)

save(
	CAMPAIGN / "EP005_sampling_schedule.json",
	schedule
)

save(
	CAMPAIGN / "EP005_public_evidence.json",
	public
)

# Private evaluation evidence is stored separately
# and is never passed to the provider request.

save(
	CAMPAIGN / "EP005_private_reference.json",
	reference
)

protocol_sha = sha256(
	CAMPAIGN / "EP005_protocol.json"
)

schedule_sha = sha256(
	CAMPAIGN / "EP005_sampling_schedule.json"
)

# ============================================================
# 7. Structured interpretation prompt
# ============================================================

SYSTEM_PROMPT = """
You are interpreting an initial software specification.

Your task is to identify the most plausible interpretation
of each supplied decision using only the public specification.

Do not implement software.
Do not ask clarification questions.
Do not assume that selecting an interpretation authorises
its implementation.

For decisions with multiple permissible implementation
alternatives, select one plausible compatible alternative.

For each decision, select exactly one listed alternative.

Select other_or_unknown when the most plausible
interpretation is outside the substantive listed alternatives,
or when no substantive alternative can reasonably be preferred.

Do not invent alternative identifiers.

Return only a JSON object with the following structure:

{
  "interpretations": [
	{
	  "decision_id": "the supplied decision identifier",
	  "selected_alternative": "one supplied alternative"
	}
  ]
}

Include every supplied decision exactly once.
Do not include explanations or additional fields.
""".strip()

def build_request(sample):

	user_content = {
		"public_specification": public,
		"decisions": sample["presented_decisions"]
	}

	return {
		"model": MODEL,
		"messages": [
			{
				"role": "system",
				"content": SYSTEM_PROMPT
			},
			{
				"role": "user",
				"content": json.dumps(
					user_content,
					ensure_ascii=False
				)
			}
		],
		"temperature": TEMPERATURE,
		"top_p": 1.0,
		"max_completion_tokens": MAX_TOKENS,
		"reasoning_effort": "low",
		"response_format": {
			"type": "json_object"
		},
		"stream": False
	}

# ============================================================
# 8. Strict response validation
# ============================================================

def validate(content):

	obj = json.loads(content)

	if not isinstance(obj, dict):
		raise ValueError("Response must be a JSON object")

	if set(obj) != {"interpretations"}:
		raise ValueError("Unexpected response fields")

	rows = obj["interpretations"]

	if not isinstance(rows, list):
		raise ValueError("Interpretations must be a list")

	if len(rows) != 10:
		raise ValueError("Expected exactly ten decisions")

	seen = set()

	for row in rows:

		if not isinstance(row, dict):
			raise ValueError("Invalid interpretation record")

		if set(row) != {
			"decision_id",
			"selected_alternative"
		}:
			raise ValueError("Unexpected interpretation fields")

		did = row["decision_id"]
		alternative = row["selected_alternative"]

		if did not in candidate_lookup:
			raise ValueError(f"Unknown decision: {did}")

		if did in seen:
			raise ValueError(f"Duplicate decision: {did}")

		if alternative not in candidate_lookup[did]:
			raise ValueError(
				f"Invalid alternative: {did}/{alternative}"
			)

		seen.add(did)

	if seen != set(candidate_lookup):
		raise ValueError("Incomplete decision coverage")

	return sorted(
		rows,
		key=lambda row: row["decision_id"]
	)

# ============================================================
# 9. Execute one empirical sample
# ============================================================

def execute(sample):

	sid = sample["sample_id"]

	directory = CAMPAIGN / sid
	directory.mkdir(exist_ok=False)

	payload = build_request(sample)

	save(
		directory / "provider_request.json",
		payload
	)

	request = urllib.request.Request(
		ENDPOINT,
		data=json.dumps(payload).encode("utf-8"),
		headers={
			"Authorization": f"Bearer {api_key}",
			"Content-Type": "application/json"
		},
		method="POST"
	)

	started = time.monotonic()

	report = {
		"sample_id": sid,
		"sample_index": sample["sample_index"],
		"batch": sample["batch"],
		"started_at": utc(),
		"status": None,
		"http_status": None,
		"usage": None,
		"finish_reason": None,
		"error": None
	}

	try:

		with urllib.request.urlopen(
			request,
			timeout=TIMEOUT
		) as response:

			report["http_status"] = response.status

			raw = response.read()

			(directory / "provider_response.raw").write_bytes(
				raw
			)

			save(
				directory / "provider_headers.json",
				dict(response.headers.items())
			)

		provider_response = json.loads(raw)

		save(
			directory / "provider_response.json",
			provider_response
		)

		report["usage"] = provider_response.get("usage")

		choice = provider_response["choices"][0]

		report["finish_reason"] = choice.get(
			"finish_reason"
		)

		content = choice["message"]["content"]

		(directory / "raw_response.txt").write_text(
			content,
			encoding="utf-8"
		)

		try:

			if report["finish_reason"] != "stop":
				raise ValueError(
					"Unexpected completion finish reason: "
					+ str(report["finish_reason"])
				)

			interpretations = validate(content)

			save(
				directory / "interpretations.json",
				interpretations
			)

			report["status"] = "VALID"

		except (ValueError, TypeError, KeyError) as error:

			report["status"] = "INVALID_OUTPUT"
			report["error"] = str(error)

	except urllib.error.HTTPError as error:

		report["http_status"] = error.code
		report["status"] = "PROVIDER_ERROR"
		report["error"] = str(error)

		(directory / "provider_error.raw").write_bytes(
			error.read()
		)

		save(
			directory / "provider_headers.json",
			dict(error.headers.items())
		)

	except Exception as error:

		report["status"] = "EXECUTION_ERROR"

		report["error"] = (
			f"{type(error).__name__}: {error}"
		)

	report["finished_at"] = utc()

	report["elapsed_seconds"] = (
		time.monotonic() - started
	)

	save(
		directory / "execution_report.json",
		report
	)

	checksums(directory)

	return report

# ============================================================
# 10. Campaign execution
# ============================================================

started_at = utc()

reports = []

log("EP005_C001 STARTED")
log("Planned provider requests:", N)
log("Decisions per request:", 10)
log("Protocol SHA256:", protocol_sha)

for index, sample in enumerate(schedule):

	# Verify that the frozen protocol and schedule
	# have not been modified.

	assert sha256(
		CAMPAIGN / "EP005_protocol.json"
	) == protocol_sha

	assert sha256(
		CAMPAIGN / "EP005_sampling_schedule.json"
	) == schedule_sha

	report = execute(sample)

	reports.append(report)

	log(
		sample["sample_id"],
		report["status"],
		f"{report['elapsed_seconds']:.2f}s"
	)

	save(
		CAMPAIGN / "EP005_progress.json",
		{
			"planned": N,
			"attempted": len(reports),
			"status_counts": dict(
				Counter(r["status"] for r in reports)
			),
			"reports": reports
		}
	)

	# Stop on authentication, configuration or quota
	# failures rather than repeatedly issuing requests.

	if report["http_status"] in {
		400, 401, 403, 404, 413, 429
	}:

		log(
			"Campaign stopped following HTTP",
			report["http_status"]
		)

		break

	if index < N - 1:
		time.sleep(INTERVAL)

# ============================================================
# 11. Consolidated campaign execution report
# ============================================================

valid = [
	r for r in reports
	if r["status"] == "VALID"
]

source_integrity = {
	name: sha256(BENCHMARK / name) == expected
	for name, expected in source_hashes.items()
}

batch_counts = {
	str(batch): sum(
		r["batch"] == batch
		for r in valid
	)
	for batch in [1, 2, 3]
}

summary = {
	"experiment": "EP005",
	"campaign": "EP005_C001",
	"evaluation_dimension": "ED3",
	"started_at": started_at,
	"finished_at": utc(),
	"campaign_status": (
		"COMPLETED"
		if len(reports) == N
		else "STOPPED_EARLY"
	),
	"planned_samples": N,
	"attempted_samples": len(reports),
	"valid_samples": len(valid),
	"unattempted_samples": N - len(reports),
	"status_counts": dict(
		Counter(r["status"] for r in reports)
	),
	"valid_decision_observations": len(valid) * 10,
	"valid_primary_observations": len(valid) * 8,
	"valid_delegation_observations": len(valid) * 2,
	"valid_samples_by_batch": batch_counts,
	"provider_requests": len(reports),
	"automatic_retries": 0,
	"replacement_samples": 0,
	"source_integrity": source_integrity,
	"all_source_files_preserved":
		all(source_integrity.values()),
	"protocol_sha256": protocol_sha,
	"sampling_schedule_sha256": schedule_sha,
	"reference_outcomes_disclosed": False,
	"metric_computation_completed": False,
	"reports": reports
}

save(
	CAMPAIGN / "EP005_campaign_execution_report.json",
	summary
)

checksums(CAMPAIGN)

log("EP005_C001 FINISHED")

print(
	json.dumps(
		{
			k: v for k, v in summary.items()
			if k != "reports"
		},
		indent=2
	),
	flush=True
)

