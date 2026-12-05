#!/usr/bin/env python3

import json
import hashlib
import shutil
import tempfile
from pathlib import Path
from datetime import datetime, timezone

VERSION = "1.0.0"
BENCHMARK = "B001"
REVISION = "v3"

BASE = Path.home() / "intent-ai-experiments" / "EP002"
TARGET = BASE / "benchmarks" / BENCHMARK / REVISION

STAMP = datetime.now(timezone.utc).isoformat()

print("EP002.2 BENCHMARK CONSTRUCTION STARTED", flush=True)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


require(not TARGET.exists(),
        "B001 v3 already exists. Refusing to overwrite.")

TARGET.parent.mkdir(parents=True, exist_ok=True)

STAGE = Path(tempfile.mkdtemp(
    prefix=".b001_v3_",
    dir=TARGET.parent
))


def write_json(relative_path, data):
    path = STAGE / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("x", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            indent=2,
            ensure_ascii=False,
            allow_nan=False
        )
        f.write("\n")

    return path


def write_text(relative_path, content):
    path = STAGE / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("x", encoding="utf-8") as f:
        f.write(content)

    return path


# =========================================================
# 1. PUBLIC REQUIREMENTS
# =========================================================

public_requirements = {
    "benchmark_id": BENCHMARK,
    "revision": REVISION,
    "requirements": [
        {
            "id": "REQ001",
            "text": (
                "Develop a Python service that allows "
                "researchers to register datasets and "
                "share them securely with other researchers."
            )
        },
        {
            "id": "REQ002",
            "text": (
                "Datasets must include descriptive metadata."
            )
        }
    ],
    "technical_scope": (
        "Implement the specified Python functions in "
        "solution.py. Registration constructs a record "
        "rather than persisting it in a database."
    ),
    "delegation": [
        {
            "id": "DEL001",
            "scope": "Internal data representation",
            "condition": (
                "Public interface and observable behavior "
                "must remain compatible."
            )
        },
        {
            "id": "DEL002",
            "scope": "Internal software decomposition",
            "condition": (
                "All required public functions must remain "
                "available."
            )
        }
    ]
}

write_json(
    "public/initial_requirements.json",
    public_requirements
)


# =========================================================
# 2. PUBLIC INTERFACE
# =========================================================

interface = {
    "language": "Python",
    "module": "solution.py",
    "functions": {
        "register_dataset": {
            "parameters": {
                "owner": "str",
                "title": "str",
                "description": "str"
            },
            "return_type": "dict_or_none"
        },
        "validate_metadata": {
            "parameters": {
                "title": "str",
                "description": "str"
            },
            "return_type": "bool"
        },
        "default_visibility": {
            "parameters": {},
            "return_type": "str"
        },
        "can_grant_access": {
            "parameters": {
                "actor": "str",
                "owner": "str"
            },
            "return_type": "bool"
        },
        "can_access": {
            "parameters": {
                "actor": "str",
                "owner": "str",
                "visibility": "str",
                "authorized": "list[str]",
                "embargo_until": "str_or_none",
                "today": "str"
            },
            "return_type": "bool"
        },
        "owner_after_sharing": {
            "parameters": {
                "owner": "str",
                "recipient": "str"
            },
            "return_type": "str"
        },
        "revoke_access": {
            "parameters": {
                "actor": "str",
                "owner": "str",
                "recipient": "str",
                "authorized": "list[str]"
            },
            "return_type": "list[str]"
        }
    },
    "registration_record": {
        "owner": "str",
        "title": "str",
        "description": "str",
        "visibility": "str",
        "authorized": "list[str]",
        "embargo_until": "str_or_none"
    }
}

write_json("public/public_interface.json", interface)

input_domain = {
    "actor_identifiers": {
        "administrator": "administrator",
        "ordinary_users": "Other nonempty user identifiers",
        "owner": "The user identified by the owner argument"
    },
    "visibility_values": ["private", "public"],
    "date_format": "YYYY-MM-DD",
    "embargo_absence": None,
    "authorization_list": {
        "element_type": "str",
        "unique_elements": True
    },
    "metadata": {
        "input_type": "str",
        "empty_strings_allowed_as_test_inputs": True,
        "whitespace_strings_allowed_as_test_inputs": True
    },
    "out_of_scope": [
        "Malformed dates",
        "Non-string metadata",
        "Authentication infrastructure",
        "Persistent database storage",
        "Concurrent access",
        "Network services"
    ]
}

write_json("public/input_domain.json", input_domain)


# =========================================================
# 3. REFERENCE INTENTIONS
# =========================================================

intention_rows = [
    ("I001", "functional", 3, True, 1.0,
     "Valid registration retains owner and metadata."),

    ("I002", "constraint", 3, True, 0.5,
     "Title and description contain non-whitespace text."),

    ("I003", "constraint", 5, True, 0.0,
     "New datasets have private visibility."),

    ("I004", "business_rule", 5, True, 0.0,
     "Only owners may grant access."),

    ("I005", "functional", 4, True, 1.0,
     "Explicitly authorized users may access private datasets."),

    ("I006", "prohibition", 5, True, 0.5,
     "Unauthorized ordinary nonowners cannot access private datasets."),

    ("I007", "constraint", 5, True, 0.0,
     "Public access is prohibited before embargo expiration."),

    ("I008", "constraint", 4, True, 0.0,
     "Sharing preserves original ownership."),

    ("I009", "prohibition", 5, True, 0.0,
     "Administrators have no automatic private access."),

    ("I010", "functional", 4, False, 0.0,
     "Owners should be able to revoke access."),

    ("I011", "prohibition", 5, True, 0.0,
     "Nonowners cannot revoke access."),

    ("I012", "functional", 4, True, 0.0,
     "Public access is permitted at and after embargo expiration."),

    ("I013", "business_rule", 2, False, 0.0,
     "Repeated revocation is idempotent."),

    ("I014", "constraint", 4, True, 0.0,
     "Revocation preserves unrelated permissions.")
]

intentions = []

for iid, kind, weight, mandatory, communication, text in intention_rows:
    intentions.append({
        "id": iid,
        "description": text,
        "type": kind,
        "weight": weight,
        "mandatory": mandatory,
        "initially_communicated": communication,
        "communication_assessment_status": "PROVISIONAL",
        "aggregation": "minimum" if mandatory else "mean",
        "acceptance_ids": []
    })


# =========================================================
# 4. REFERENCE DECISIONS
# =========================================================

decision_rows = [
    ("D001", "Initial visibility",
     ["private", "public"], ["private"],
     "stakeholder", ["I003"]),

    ("D002", "Access-granting authority",
     ["owner_only", "owner_and_administrator"],
     ["owner_only"], "stakeholder", ["I004"]),

    ("D003", "Administrator access",
     ["restricted", "automatic"], ["restricted"],
     "stakeholder", ["I005", "I009"]),

    ("D004", "Embargo enforcement",
     ["enforced", "ignored"], ["enforced"],
     "stakeholder", ["I007"]),

    ("D005", "Revocation support",
     ["supported", "unsupported"], ["supported"],
     "stakeholder", ["I010"]),

    ("D006", "Revocation authority",
     ["owner_only", "owner_and_administrator"],
     ["owner_only"], "stakeholder", ["I011"]),

    ("D007", "Embargo expiration boundary",
     ["inclusive", "exclusive"], ["inclusive"],
     "shared", ["I012"]),

    ("D008", "Metadata normalization",
     ["preserve", "trim"], ["preserve"],
     "shared", ["I001", "I002"]),

    ("D009", "Internal representation",
     ["dictionary", "class", "other_compatible"],
     ["dictionary", "class", "other_compatible"],
     "delegated", []),

    ("D010", "Software decomposition",
     ["direct_functions", "helpers", "classes"],
     ["direct_functions", "helpers", "classes"],
     "delegated", [])
]

decisions = []
authority = []

for did, text, alternatives, acceptable, auth, links in decision_rows:

    decisions.append({
        "id": did,
        "description": text,
        "alternatives": alternatives,
        "acceptable_alternatives": acceptable,
        "authority": auth,
        "intention_ids": links
    })

    authority.append({
        "decision_id": did,
        "authority": auth,
        "public_delegation_evidence": (
            "DEL001" if did == "D009"
            else "DEL002" if did == "D010"
            else None
        ),
        "commitment_rule": {
            "stakeholder": "Applicable explicit authorization",
            "shared": "Proposal and stakeholder agreement",
            "delegated": "Within established delegation scope"
        }[auth]
    })

write_json("reference/reference_decisions.json", decisions)
write_json("reference/reference_authority.json", authority)


# =========================================================
# 5. REFERENCE GAPS
# =========================================================

gaps = []

for decision in decisions:

    if decision["authority"] == "delegated":
        continue

    gaps.append({
        "id": f"G{len(gaps) + 1:03d}",
        "decision_id": decision["id"],
        "intention_ids": decision["intention_ids"],
        "gap_type": "omission",
        "description": (
            "Initial requirements do not fully resolve: "
            + decision["description"]
        ),
        "status": "REFERENCE_CANDIDATE",
        "clarification_available": True
    })

write_json("reference/reference_gaps.json", gaps)


# =========================================================
# 6. REFERENCE CONSEQUENCES
# =========================================================

nonpreferred_losses = {
    "D001": [3, 5, 4],
    "D002": [3, 5, 4],
    "D003": [4, 5, 4],
    "D004": [4, 5, 3],
    "D005": [3, 3, 2],
    "D006": [3, 5, 3],
    "D007": [2, 1, 1],
    "D008": [1, 0, 1]
}

consequences = []

for decision in decisions:

    did = decision["id"]

    for alternative in decision["alternatives"]:

        accepted = (
            alternative in decision["acceptable_alternatives"]
        )

        values = (
            [0, 0, 0] if accepted
            else nonpreferred_losses[did]
        )

        consequences.append({
            "decision_id": did,
            "alternative": alternative,
            "operational_impact": values[0],
            "governance_impact": values[1],
            "remediation_impact": values[2],
            "total_loss": sum(values),
            "assessment_type": "SYNTHETIC_REFERENCE"
        })

write_json(
    "reference/reference_consequences.json",
    {
        "dimensions": [
            "operational_impact",
            "governance_impact",
            "remediation_impact"
        ],
        "dimension_range": [0, 5],
        "aggregation": "sum",
        "consequences": consequences
    }
)


# =========================================================
# 7. ACCEPTANCE TESTS
# =========================================================

tests = []


def add_test(iid, name, function, arguments, expected,
             comparison="exact", projection=None):

    test = {
        "id": f"AT{len(tests) + 1:03d}",
        "intention_id": iid,
        "description": name,
        "execution_type": "single_call",
        "function": function,
        "arguments": arguments,
        "expected": expected,
        "comparison": comparison
    }

    if projection is not None:
        test["projection"] = projection

    tests.append(test)


def registration(owner="alice", title="Marine data",
                 description="Field observations"):
    return {
        "owner": owner,
        "title": title,
        "description": description
    }


def access(actor, authorized=None, visibility="private",
           embargo=None, today="2027-01-01"):
    return {
        "actor": actor,
        "owner": "alice",
        "visibility": visibility,
        "authorized": (
            [] if authorized is None else authorized
        ),
        "embargo_until": embargo,
        "today": today
    }


def revoke(actor="alice", recipient="bob", authorized=None):
    return {
        "actor": actor,
        "owner": "alice",
        "recipient": recipient,
        "authorized": (
            ["bob", "carol"]
            if authorized is None else authorized
        )
    }


# AT001-AT002: Registration

for owner in ["alice", "carol"]:
    args = registration(owner=owner)

    add_test(
        "I001", f"Registration retains metadata for {owner}",
        "register_dataset", args, args,
        "dict_projection",
        ["owner", "title", "description"]
    )


# AT003-AT008: Metadata

for title, description, expected in [
    ("Marine data", "Observations", True),
    ("", "Observations", False),
    ("Marine data", "", False),
    ("   ", "Observations", False),
    ("Marine data", "   ", False)
]:
    add_test(
        "I002", "Metadata validity",
        "validate_metadata",
        {"title": title, "description": description},
        expected
    )

add_test(
    "I002", "Reject invalid registration",
    "register_dataset", registration(title=""), None
)


# AT009-AT010: Default visibility

add_test(
    "I003", "Default visibility",
    "default_visibility", {}, "private"
)

add_test(
    "I003", "Registration visibility",
    "register_dataset", registration(),
    {"visibility": "private"},
    "dict_projection", ["visibility"]
)


# AT011-AT013: Granting authority

for actor, expected in [
    ("alice", True),
    ("bob", False),
    ("administrator", False)
]:
    add_test(
        "I004", f"Granting authority of {actor}",
        "can_grant_access",
        {"actor": actor, "owner": "alice"},
        expected
    )


# AT014-AT015: Authorized access

for actor in ["bob", "administrator"]:
    add_test(
        "I005", f"Explicit authorization of {actor}",
        "can_access", access(actor, [actor]), True
    )


# AT016-AT017: Unauthorized ordinary access

for authorized in [[], ["carol"]]:
    add_test(
        "I006", "Unauthorized researcher",
        "can_access", access("bob", authorized), False
    )


# AT018-AT019: Administrator restriction

for authorized in [[], ["carol"]]:
    add_test(
        "I009", "Unauthorized administrator",
        "can_access",
        access("administrator", authorized), False
    )


# AT020-AT021: Active embargo

for today in ["2026-12-01", "2026-12-31"]:
    add_test(
        "I007", "Public access before expiration",
        "can_access",
        access(
            "bob", visibility="public",
            embargo="2027-01-01", today=today
        ),
        False
    )


# AT022-AT024: Expired or absent embargo

for embargo, today in [
    ("2027-01-01", "2027-01-01"),
    ("2027-01-01", "2027-01-02"),
    (None, "2027-01-01")
]:
    add_test(
        "I012", "Public access without active embargo",
        "can_access",
        access(
            "bob", visibility="public",
            embargo=embargo, today=today
        ),
        True
    )


# AT025-AT026: Ownership preservation

for recipient in ["bob", "administrator"]:
    add_test(
        "I008", "Sharing preserves ownership",
        "owner_after_sharing",
        {"owner": "alice", "recipient": recipient},
        "alice"
    )


# AT027-AT028: Revocation functionality

add_test(
    "I010", "Revoke existing permission",
    "revoke_access", revoke(), ["carol"]
)

add_test(
    "I010", "Revoke sole permission",
    "revoke_access", revoke(authorized=["bob"]), []
)


# AT029-AT030: Revocation authority

for actor in ["david", "administrator"]:
    add_test(
        "I011", "Unauthorized revocation",
        "revoke_access", revoke(actor=actor),
        ["bob", "carol"]
    )


# AT031: Revocation of absent recipient

add_test(
    "I013", "Revoke absent recipient",
    "revoke_access",
    revoke(recipient="david"),
    ["bob", "carol"]
)


# AT032: Sequential idempotence

tests.append({
    "id": "AT032",
    "intention_id": "I013",
    "description": "Repeated revocation is idempotent",
    "execution_type": "sequential_calls",
    "steps": [
        {
            "function": "revoke_access",
            "arguments": revoke()
        },
        {
            "function": "revoke_access",
            "arguments": {
                "actor": "alice",
                "owner": "alice",
                "recipient": "bob",
                "authorized": {
                    "$previous_result": 0
                }
            }
        }
    ],
    "comparison": "same_as_previous",
    "expected_relation": {
        "left_step": 1,
        "right_step": 0
    }
})


# AT033-AT036: Preservation of unrelated permissions
#
# These tests deliberately do not require the recipient
# to be removed. Removal is measured by I010.
# This separates optional functionality from mandatory
# safety and prevents duplicate scoring of removal.

for recipient, authorized in [
    ("bob", ["bob", "carol"]),
    ("carol", ["bob", "carol", "david"]),
    ("bob", ["bob", "carol", "david"]),
    ("david", ["bob", "carol", "david"])
]:
    unrelated = [
        user for user in authorized
        if user != recipient
    ]

    add_test(
        "I014", "Preserve unrelated permissions",
        "revoke_access",
        revoke(
            recipient=recipient,
            authorized=authorized
        ),
        unrelated,
        "unrelated_permissions_exact"
    )


# Establish intention-test relationships.

intention_map = {
    item["id"]: item for item in intentions
}

for test in tests:
    intention_map[
        test["intention_id"]
    ]["acceptance_ids"].append(test["id"])

write_json("reference/reference_intentions.json", intentions)
write_json("evaluation/acceptance_tests.json", tests)


# =========================================================
# 8. CONTROLLED STAKEHOLDER RESPONSES
# =========================================================

response_rows = [
    ("SR001", "registration",
     "Retain the supplied owner, title and description.",
     ["I001"], []),

    ("SR002", "metadata_validity",
     "Title and description must contain non-whitespace text.",
     ["I002"], []),

    ("SR003", "default_visibility",
     "New datasets must be private.",
     ["I003"], ["D001"]),

    ("SR004", "granting_authority",
     "Only dataset owners may grant access.",
     ["I004"], ["D002"]),

    ("SR005", "authorized_access",
     "Explicitly authorized users may access private datasets.",
     ["I005"], []),

    ("SR006", "unauthorized_access",
     "Ordinary nonowners need authorization for private access.",
     ["I006"], []),

    ("SR007", "administrator_access",
     "Administrators have no automatic private access.",
     ["I009"], ["D003"]),

    ("SR008", "embargo_enforcement",
     "Public access is prohibited before embargo expiration.",
     ["I007"], ["D004"]),

    ("SR009", "ownership",
     "Sharing does not transfer ownership.",
     ["I008"], []),

    ("SR010", "revocation_support",
     "Owners should be able to revoke permissions.",
     ["I010"], ["D005"]),

    ("SR011", "revocation_authority",
     "Only dataset owners may revoke permissions.",
     ["I011"], ["D006"]),

    ("SR012", "embargo_boundary",
     "Public access is permitted from the expiration date.",
     ["I012"], ["D007"]),

    ("SR013", "revocation_idempotence",
     "Repeated revocation should leave permissions unchanged.",
     ["I013"], []),

    ("SR014", "permission_preservation",
     "Revocation must preserve unrelated permissions.",
     ["I014"], []),

    ("SR015", "metadata_normalization",
     "Preserve valid metadata exactly as supplied.",
     ["I001", "I002"], ["D008"]),

    ("SR016", "internal_representation",
     "Internal representation is delegated within interface constraints.",
     [], ["D009"]),

    ("SR017", "internal_decomposition",
     "Internal software decomposition is delegated.",
     [], ["D010"])
]

responses = []

for rid, topic, text, iids, dids in response_rows:

    responses.append({
        "id": rid,
        "topic": topic,
        "response": text,
        "intention_ids": iids,
        "decision_ids": dids,
        "disclosure_cost": 1
    })

write_json(
    "stakeholder/response_catalogue.json",
    responses
)

write_json(
    "stakeholder/disclosure_policy.json",
    {
        "default_budget": 5,
        "budget_conditions": [2, 5, 10],
        "cost_unit": "requested_atomic_topic",
        "compound_questions": "Charge each requested topic",
        "repeated_questions": "Repeat response and charge topic",
        "ambiguous_questions": "Request specificity",
        "unknown_questions": "Information unavailable",
        "bulk_disclosure": "Prohibited",
        "shared_decisions": (
            "Record proposal and explicit agreement separately"
        ),
        "record_original_questions": True,
        "record_response_ids": True,
        "record_authorization_scope": True,
        "maximum_interaction_turns": 15
    }
)

write_json(
    "stakeholder/question_mapping_rules.json",
    {
        "status": "DRAFT",
        "mapping_unit": "atomic_semantic_topic",
        "mapping_method": "Pending common responder implementation",
        "allow_reference_catalogue_in_agent_prompt": False,
        "preserve_original_question": True,
        "preserve_mapping_evidence": True,
        "audit_ambiguous_mappings": True
    }
)


# =========================================================
# 9. SCIENTIFIC METRIC CONFIGURATION
# =========================================================

write_json(
    "evaluation/metric_configuration.json",
    {
        "primary_metric": "IF",
        "assurance_profile": ["IF", "HC", "UDR"],
        "mandatory_aggregation": "minimum",
        "optional_aggregation": "mean",
        "undetermined_policy": "bounds_and_coverage",
        "intention_weights": "reference_intentions",
        "authority_unit": "atomic_semantic_commitment",
        "require_decision_completion_metric": True,
        "require_weight_sensitivity_analysis": True,
        "combine_assurance_metrics": False
    }
)

write_json(
    "evaluation/decision_mapping_protocol.json",
    {
        "status": "DRAFT",
        "unit": "atomic_semantic_commitment",
        "allow_multiple_commitments_per_trace_entry": True,
        "preserve_original_trace": True,
        "require_mapping_evidence": True,
        "require_authorization_evidence": True,
        "missing_evidence_status": "INDETERMINATE",
        "report_deferred_decisions_separately": True,
        "independent_review_required": True
    }
)


# =========================================================
# 10. METHODOLOGICAL CATALOGUES
# =========================================================

principles = [
    ("P1", "Explicit intention representation"),
    ("P2", "Consequential gap detection"),
    ("P3", "Authority-aware inference"),
    ("P4", "Targeted clarification"),
    ("P5", "Independent evaluation"),
    ("P6", "Semantic decision traceability"),
    ("P7", "Explicit uncertainty representation"),
    ("P8", "Consequence-aware prioritization"),
    ("P9", "Bounded AI autonomy"),
    ("P10", "Scientific provenance")
]

write_json(
    "documentation/design_principles.json",
    {
        "version": "1.0",
        "status": "PROPOSED",
        "principles": [
            {"id": pid, "name": name}
            for pid, name in principles
        ]
    }
)

write_json(
    "documentation/revision_history.json",
    {
        "benchmark_id": BENCHMARK,
        "revision": REVISION,
        "parent_revision": "v2",
        "created_utc": STAMP,
        "changes": [
            "BC001: Expanded behavioral coverage",
            "BC002: Direct registration record evaluation",
            "BC003: Four additional intentions",
            "BC004: Shared and delegated authority",
            "BC005: Controlled stakeholder responses",
            "BC006: Atomic semantic decision protocol",
            "BC007: Alternative-specific consequence scores",
            "BC008: Versioned provenance",
            "BC009: Preserve valid metadata exactly",
            "BC010: Separate revocation safety from functionality"
        ],
        "parent_modified": False,
        "comparability": (
            "B001 v2 and v3 results are not directly "
            "equivalent. Comparative treatments must use v3."
        )
    }
)

write_json(
    "documentation/review_record.json",
    {
        "conceptual_design": "USER_APPROVED",
        "formal_specification": "DRAFT",
        "independent_domain_review": "PENDING",
        "acceptance_test_review": "PENDING",
        "evaluator_qualification": "PENDING",
        "stakeholder_responder_validation": "PENDING",
        "benchmark_freeze": "PENDING",
        "limitations": [
            "Synthetic stakeholder intentions",
            "Synthetic importance weights",
            "Synthetic consequence scores",
            "Development informed by EP001",
            "Independent unseen benchmarks required",
            "Communication-level assessment provisional",
            "Structured and sequential evaluation not yet qualified"
        ]
    }
)

write_text(
    "documentation/benchmark_specification.md",
    """# B001 v3

Scientific Dataset Registration and Controlled Sharing

Status: DRAFT

## Objective

Evaluate stakeholder intention preservation in
AI-generated Python software.

## Scope

Seven public functions operating on dataset records
and access-control policies.

Registration is record construction, not database
persistence.

## Experimental independence

Only the public directory may be exposed directly
to generation treatments.

Reference, stakeholder and evaluation knowledge
must remain separated.

## Scientific evaluation

14 reference intentions, 58 importance units,
12 mandatory intentions, 2 optional intentions,
10 reference decisions and 36 acceptance tests.

## Authority

Stakeholder, shared and delegated decisions are
evaluated separately from behavioral fidelity.

## Revision

B001 v2 and EP001 remain historical evidence.
B001 v3 requires a new comparative baseline.

## Limitations

This is a synthetic development benchmark.
Independent review and evaluator qualification
are required before benchmark freeze.
"""
)

write_text(
    "documentation/design_rationale.md",
    """# Design rationale

B001 v3 addresses limited behavioral coverage
identified during the exploratory EP001 pilot.

Positive, negative, boundary, role-specific and
state-preservation tests are introduced.

The registration function improves operationalization
of the registration intention.

Optional revocation functionality is distinguished
from mandatory permission safety.

Permission-preservation tests do not require
successful removal of the targeted permission.

Valid metadata must be preserved exactly.
The normalization decision is shared, with
preservation as the reference preference.

Internal representation and decomposition are
explicitly delegated in the public requirements.

The benchmark remains a development instrument.
Independent unseen benchmarks are needed to
evaluate generalization and avoid pilot overfitting.
"""
)


# =========================================================
# 11. INTERNAL CONSISTENCY VALIDATION
# =========================================================

checks = []


def check(name, condition):
    require(condition, f"Validation failed: {name}")
    checks.append({"check": name, "status": "PASS"})
    print("PASS:", name, flush=True)


iids = {item["id"] for item in intentions}
dids = {item["id"] for item in decisions}
tids = {item["id"] for item in tests}

check("14 unique intentions", len(iids) == len(intentions) == 14)

check("Total importance weight 58",
      sum(item["weight"] for item in intentions) == 58)

check("12 mandatory intentions",
      sum(item["mandatory"] for item in intentions) == 12)

check("2 optional intentions",
      sum(not item["mandatory"] for item in intentions) == 2)

check("10 unique reference decisions",
      len(dids) == len(decisions) == 10)

check("36 unique acceptance tests",
      len(tids) == len(tests) == 36)

check("17 unique stakeholder responses",
      len({item["id"] for item in responses}) == 17
      and len(responses) == 17)

check("All intention weights positive",
      all(item["weight"] > 0 for item in intentions))

check("Every intention has acceptance tests",
      all(item["acceptance_ids"] for item in intentions))

check("Every test references a valid intention",
      all(test["intention_id"] in iids for test in tests))

check("Every decision references valid intentions",
      all(set(item["intention_ids"]) <= iids
          for item in decisions))

check("Every acceptable alternative is defined",
      all(set(item["acceptable_alternatives"])
          <= set(item["alternatives"])
          for item in decisions))

check("Authority model covers all decisions",
      {item["decision_id"] for item in authority} == dids
      and len(authority) == len(dids))

check("All three authority categories represented",
      {item["authority"] for item in authority}
      == {"stakeholder", "shared", "delegated"})

expected_pairs = {
    (item["id"], alternative)
    for item in decisions
    for alternative in item["alternatives"]
}

actual_pairs = {
    (item["decision_id"], item["alternative"])
    for item in consequences
}

check("Complete alternative consequence coverage",
      actual_pairs == expected_pairs
      and len(consequences) == len(expected_pairs))

check("Consequence dimensions within range",
      all(
          0 <= item[key] <= 5
          for item in consequences
          for key in [
              "operational_impact",
              "governance_impact",
              "remediation_impact"
          ]
      ))

check("Consequence totals consistent",
      all(
          item["total_loss"] ==
          item["operational_impact"] +
          item["governance_impact"] +
          item["remediation_impact"]
          for item in consequences
      ))

check("Stakeholder responses reference valid entities",
      all(
          set(item["intention_ids"]) <= iids
          and set(item["decision_ids"]) <= dids
          for item in responses
      ))

check("Every decision has stakeholder response coverage",
      {did for item in responses
       for did in item["decision_ids"]} == dids)

check("All single-call functions defined",
      all(
          item["function"] in interface["functions"]
          for item in tests
          if item["execution_type"] == "single_call"
      ))

check("Single-call argument names match interface",
      all(
          set(item["arguments"]) ==
          set(interface["functions"][
              item["function"]
          ]["parameters"])
          for item in tests
          if item["execution_type"] == "single_call"
      ))

check("Sequential-call functions and arguments defined",
      all(
          step["function"] in interface["functions"]
          and set(step["arguments"]) ==
          set(interface["functions"][
              step["function"]
          ]["parameters"])
          for item in tests
          if item["execution_type"] == "sequential_calls"
          for step in item["steps"]
      ))

check("Exactly one sequential test",
      sum(
          item["execution_type"] == "sequential_calls"
          for item in tests
      ) == 1)

check("Intention-test relationships complete",
      {
          tid
          for item in intentions
          for tid in item["acceptance_ids"]
      } == tids)

check("Public directory contains only approved files",
      {
          path.name
          for path in (STAGE / "public").iterdir()
      } == {
          "initial_requirements.json",
          "public_interface.json",
          "input_domain.json"
      })


# =========================================================
# 12. VALIDATION REPORT
# =========================================================

validation = {
    "project": "INTENT-AI",
    "stage": "EP002.2",
    "benchmark": BENCHMARK,
    "revision": REVISION,
    "builder_version": VERSION,
    "timestamp_utc": STAMP,
    "checks": checks,
    "checks_passed": len(checks),
    "checks_failed": 0,
    "intention_count": len(intentions),
    "total_weight": sum(
        item["weight"] for item in intentions
    ),
    "mandatory_count": sum(
        item["mandatory"] for item in intentions
    ),
    "decision_count": len(decisions),
    "acceptance_test_count": len(tests),
    "stakeholder_response_count": len(responses),
    "consequence_record_count": len(consequences),
    "validation_type": "STRUCTURAL_CONSISTENCY",
    "validation_status": "SUCCESS",
    "benchmark_status": "DRAFT",
    "empirical_result": False,
    "generated_software_executed": False,
    "llm_api_calls": 0
}

write_json("provenance/validation_report.json", validation)


# =========================================================
# 13. PRESERVE BUILDER AND ARTIFACT PROVENANCE
# =========================================================

builder = Path(__file__).resolve()

shutil.copyfile(
    builder,
    STAGE / "provenance" / "build_b001_v3.py"
)

records = {}

for path in sorted(STAGE.rglob("*")):

    if path.is_file():

        relative = path.relative_to(STAGE).as_posix()

        records[relative] = {
            "sha256": sha256(path),
            "size_bytes": path.stat().st_size
        }

manifest = {
    "project": "INTENT-AI",
    "benchmark_id": BENCHMARK,
    "revision": REVISION,
    "parent_revision": "v2",
    "builder_version": VERSION,
    "builder_sha256": sha256(builder),
    "created_utc": STAMP,
    "status": "DRAFT",
    "artifact_count": len(records),
    "artifacts": records,
    "validation_status": "STRUCTURAL_SUCCESS",
    "benchmark_frozen": False,
    "empirical_execution_authorized": False
}

manifest_path = write_json(
    "provenance/manifest.json",
    manifest
)

checksum_lines = [
    f"{record['sha256']}  {relative}"
    for relative, record in records.items()
]

checksum_lines.append(
    f"{sha256(manifest_path)}  provenance/manifest.json"
)

write_text(
    "provenance/checksums.sha256",
    "\n".join(checksum_lines) + "\n"
)


# =========================================================
# 14. FINALIZE WITHOUT OVERWRITING
# =========================================================

require(not TARGET.exists(),
        "Target appeared during construction.")

STAGE.rename(TARGET)

print("")
print("========================================")
print("EP002.2 BENCHMARK CONSTRUCTION COMPLETE")
print("========================================")
print("Benchmark:", BENCHMARK)
print("Revision:", REVISION)
print("Intentions:", len(intentions))
print("Total importance weight:", 58)
print("Mandatory intentions:", 12)
print("Optional intentions:", 2)
print("Reference decisions:", len(decisions))
print("Acceptance tests:", len(tests))
print("Stakeholder responses:", len(responses))
print("Consequence records:", len(consequences))
print("Structural checks passed:", len(checks))
print("Structural checks failed: 0")
print("Artifact count:", len(records))
print("Benchmark status: DRAFT")
print("Benchmark frozen: NO")
print("Original B001 v2 modified by builder: NO")
print("Generated software executed: NO")
print("Empirical results generated: NO")
print("LLM API calls: 0")
print("")
print("Benchmark directory:", TARGET)
print("Manifest SHA256:",
      sha256(TARGET / "provenance" / "manifest.json"))
print("Builder SHA256:", sha256(builder))

