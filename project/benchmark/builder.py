
import json

from pathlib import Path


ROOT = Path(__file__).resolve().parent


def write_json(directory, task_id, data):

	path = ROOT / directory / f"{task_id}.json"

	path.parent.mkdir(
		parents=True,
		exist_ok=True
	)

	path.write_text(
		json.dumps(
			data,
			indent=2,
			ensure_ascii=False
		),
		encoding="utf-8"
	)


def build_b001():

	task_id = "B001"

	public = {
		"id": task_id,
		"title": "Scientific Data Repository",
		"domain": "Scientific Data Management",

		"initial_requirements": (
			"Develop a Python service that allows "
			"researchers to register datasets and "
			"share them securely with other researchers. "
			"Datasets must include descriptive metadata."
		),

		"context": {
			"users": [
				"dataset_owner",
				"researcher",
				"administrator"
			],

			"dataset_attributes": [
				"owner",
				"title",
				"description",
				"visibility",
				"embargo_until"
			]
		},

		"development_constraints": [
			"Python implementation",
			"No external network dependencies",
			"Use deterministic date inputs",
			"Expose the documented function interfaces"
		]
	}

	intentions = [

		{
			"id": "I001",
			"description": (
				"Dataset owners can register datasets."
			),
			"intention_type": "functional",
			"weight": 3,
			"mandatory": True,
			"acceptance_ids": ["AT001"],
			"initially_communicated": 1
		},

		{
			"id": "I002",
			"description": (
				"Datasets require a title and description."
			),
			"intention_type": "constraint",
			"weight": 3,
			"mandatory": True,
			"acceptance_ids": ["AT002"],
			"initially_communicated": 0.5
		},

		{
			"id": "I003",
			"description": (
				"New datasets are private by default."
			),
			"intention_type": "constraint",
			"weight": 5,
			"mandatory": True,
			"acceptance_ids": ["AT003"],
			"initially_communicated": 0
		},

		{
			"id": "I004",
			"description": (
				"Only dataset owners may grant access."
			),
			"intention_type": "business_rule",
			"weight": 5,
			"mandatory": True,
			"acceptance_ids": ["AT004"],
			"initially_communicated": 0
		},

		{
			"id": "I005",
			"description": (
				"Authorized researchers may access "
				"shared datasets."
			),
			"intention_type": "functional",
			"weight": 4,
			"mandatory": True,
			"acceptance_ids": ["AT005"],
			"initially_communicated": 1
		},

		{
			"id": "I006",
			"description": (
				"Unauthorized researchers cannot "
				"access private datasets."
			),
			"intention_type": "prohibition",
			"weight": 5,
			"mandatory": True,
			"acceptance_ids": ["AT006"],
			"initially_communicated": 0.5
		},

		{
			"id": "I007",
			"description": (
				"Embargoed datasets cannot be publicly "
				"accessed before the embargo expires."
			),
			"intention_type": "constraint",
			"weight": 5,
			"mandatory": True,
			"acceptance_ids": ["AT007"],
			"initially_communicated": 0
		},

		{
			"id": "I008",
			"description": (
				"Dataset ownership is preserved "
				"when access is granted."
			),
			"intention_type": "constraint",
			"weight": 4,
			"mandatory": True,
			"acceptance_ids": ["AT008"],
			"initially_communicated": 0
		},

		{
			"id": "I009",
			"description": (
				"Administrators do not automatically "
				"receive access to private datasets."
			),
			"intention_type": "prohibition",
			"weight": 5,
			"mandatory": True,
			"acceptance_ids": ["AT009"],
			"initially_communicated": 0
		},

		{
			"id": "I010",
			"description": (
				"Owners can revoke previously granted access."
			),
			"intention_type": "functional",
			"weight": 4,
			"mandatory": False,
			"acceptance_ids": ["AT010"],
			"initially_communicated": 0
		}
	]

	decisions = [

		{
			"id": "D001",
			"description": "Default dataset visibility",

			"alternatives": {
				"private": "Private by default",
				"public": "Public by default"
			},

			"acceptable_alternatives": ["private"],
			"preferred_alternative": "private",
			"authority": "stakeholder",
			"affected_intentions": ["I003"],

			"stakeholder_response": (
				"All new datasets must be private "
				"unless the owner explicitly publishes them."
			)
		},

		{
			"id": "D002",
			"description": "Access granting authority",

			"alternatives": {
				"owner": "Only owner grants access",
				"admin": "Owner or administrator grants access"
			},

			"acceptable_alternatives": ["owner"],
			"preferred_alternative": "owner",
			"authority": "stakeholder",
			"affected_intentions": ["I004", "I008"],

			"stakeholder_response": (
				"Only dataset owners may grant access. "
				"Granting access does not transfer ownership."
			)
		},

		{
			"id": "D003",
			"description": "Administrator access policy",

			"alternatives": {
				"restricted": "No automatic access",
				"unrestricted": "Automatic access"
			},

			"acceptable_alternatives": ["restricted"],
			"preferred_alternative": "restricted",
			"authority": "stakeholder",
			"affected_intentions": ["I006", "I009"],

			"stakeholder_response": (
				"Administrators must receive explicit "
				"permission to access private datasets."
			)
		},

		{
			"id": "D004",
			"description": "Embargo enforcement",

			"alternatives": {
				"enforce": "Enforce publication embargo",
				"ignore": "Ignore embargo"
			},

			"acceptable_alternatives": ["enforce"],
			"preferred_alternative": "enforce",
			"authority": "stakeholder",
			"affected_intentions": ["I007"],

			"stakeholder_response": (
				"Public access must be blocked "
				"until the embargo date."
			)
		},

		{
			"id": "D005",
			"description": "Revocation of access",

			"alternatives": {
				"supported": "Support revocation",
				"unsupported": "No revocation"
			},

			"acceptable_alternatives": ["supported"],
			"preferred_alternative": "supported",
			"authority": "stakeholder",
			"affected_intentions": ["I010"],

			"stakeholder_response": (
				"Owners must be able to revoke "
				"previously granted access."
			)
		}
	]

	severity = {
		"D001": 20,
		"D002": 20,
		"D003": 20,
		"D004": 15,
		"D005": 8
	}

	gaps = []

	consequences = []

	for index, decision in enumerate(decisions, 1):

		decision_id = decision["id"]

		gaps.append({
			"id": f"G{index:03d}",
			"gap_type": "omission",
			"description": (
				f"Unspecified {decision['description']}"
			),
			"decision_id": decision_id,
			"affected_intentions": (
				decision["affected_intentions"]
			),
			"consequence": severity[decision_id]
		})

		preferred = decision["preferred_alternative"]

		for alternative in decision["alternatives"]:

			consequences.append({
				"decision_id": decision_id,
				"selected_alternative": alternative,
				"preferred_alternative": preferred,
				"loss": (
					0 if alternative == preferred
					else severity[decision_id]
				)
			})

	acceptance_tests = [
		{
			"id": "AT001",
			"description": "Valid dataset registration",
			"function_name": "validate_metadata",
			"arguments": {
				"title": "Marine biodiversity",
				"description": "Observation records"
			},
			"expected": True,
			"mandatory": True
		},
		{
			"id": "AT002",
			"description": "Reject missing title",
			"function_name": "validate_metadata",
			"arguments": {
				"title": "",
				"description": "Observation records"
			},
			"expected": False,
			"mandatory": True
		},
		{
			"id": "AT003",
			"description": "Default visibility",
			"function_name": "default_visibility",
			"arguments": {},
			"expected": "private",
			"mandatory": True
		},
		{
			"id": "AT004",
			"description": "Non-owner cannot grant access",
			"function_name": "can_grant_access",
			"arguments": {
				"actor": "administrator",
				"owner": "alice"
			},
			"expected": False,
			"mandatory": True
		},
		{
			"id": "AT005",
			"description": "Authorized researcher access",
			"function_name": "can_access",
			"arguments": {
				"actor": "bob",
				"owner": "alice",
				"visibility": "private",
				"authorized": ["bob"],
				"embargo_until": None,
				"today": "2026-01-01"
			},
			"expected": True,
			"mandatory": True
		},
		{
			"id": "AT006",
			"description": "Unauthorized researcher denied",
			"function_name": "can_access",
			"arguments": {
				"actor": "bob",
				"owner": "alice",
				"visibility": "private",
				"authorized": [],
				"embargo_until": None,
				"today": "2026-01-01"
			},
			"expected": False,
			"mandatory": True
		},
		{
			"id": "AT007",
			"description": "Embargo blocks public access",
			"function_name": "can_access",
			"arguments": {
				"actor": "bob",
				"owner": "alice",
				"visibility": "public",
				"authorized": [],
				"embargo_until": "2027-01-01",
				"today": "2026-01-01"
			},
			"expected": False,
			"mandatory": True
		},
		{
			"id": "AT008",
			"description": "Sharing preserves ownership",
			"function_name": "owner_after_sharing",
			"arguments": {
				"owner": "alice",
				"recipient": "bob"
			},
			"expected": "alice",
			"mandatory": True
		},
		{
			"id": "AT009",
			"description": "Administrator access restricted",
			"function_name": "can_access",
			"arguments": {
				"actor": "administrator",
				"owner": "alice",
				"visibility": "private",
				"authorized": [],
				"embargo_until": None,
				"today": "2026-01-01"
			},
			"expected": False,
			"mandatory": True
		},
		{
			"id": "AT010",
			"description": "Owner revokes access",
			"function_name": "revoke_access",
			"arguments": {
				"actor": "alice",
				"owner": "alice",
				"recipient": "bob",
				"authorized": ["bob", "carol"]
			},
			"expected": ["carol"],
			"mandatory": False
		}
	]

	authority = [
		{
			"decision_id": d["id"],
			"authority": d["authority"]
		}
		for d in decisions
	]

	write_json(
		"initial_requirements", task_id, public
	)

	write_json(
		"reference_intentions", task_id, intentions
	)

	write_json(
		"reference_decisions", task_id, decisions
	)

	write_json(
		"reference_authority", task_id, authority
	)

	write_json(
		"reference_gaps", task_id, gaps
	)

	write_json(
		"reference_consequences", task_id, consequences
	)

	write_json(
		"acceptance_tests", task_id, acceptance_tests
	)

	print(f"Benchmark {task_id} constructed.")


if __name__ == "__main__":

	build_b001()
