import re

VERSION = "1.0.0"

REFERENCE_IDS = frozenset(
	f"G{i:03d}" for i in range(1, 14)
)


def assign_correspondences(
	detection_ids,
	eligible_correspondences
):
	"""
	Compute deterministic maximum-cardinality
	bipartite matching.

	Eligibility must be established externally
	through semantic adjudication.

	No semantic similarity, consequence weights,
	treatment information or metric optimisation
	is used.
	"""

	detection_ids = list(detection_ids)

	if any(
		not isinstance(d, str)
		or not re.fullmatch(r"DG[0-9]{3,}", d)
		for d in detection_ids
	):
		raise ValueError("Invalid detection identifier")

	if len(set(detection_ids)) != len(detection_ids):
		raise ValueError("Duplicate detection identifier")

	if not isinstance(eligible_correspondences, dict):
		raise ValueError("Invalid correspondence mapping")

	if set(eligible_correspondences) != set(detection_ids):
		raise ValueError("Detection coverage mismatch")

	adjacency = {}

	for detection_id in sorted(detection_ids):

		candidates = eligible_correspondences[detection_id]

		if not isinstance(candidates, (list, tuple)):
			raise ValueError("Invalid candidate collection")

		if any(
			not isinstance(g, str)
			or g not in REFERENCE_IDS
			for g in candidates
		):
			raise ValueError("Unknown reference identifier")

		if len(set(candidates)) != len(candidates):
			raise ValueError("Duplicate candidate correspondence")

		adjacency[detection_id] = sorted(candidates)

	reference_owner = {}

	def augment(detection_id, visited):

		for reference_id in adjacency[detection_id]:

			if reference_id in visited:
				continue

			visited.add(reference_id)

			owner = reference_owner.get(reference_id)

			if owner is None or augment(owner, visited):

				reference_owner[reference_id] = detection_id

				return True

		return False

	for detection_id in sorted(detection_ids):
		augment(detection_id, set())

	selected = {
		detection_id: reference_id
		for reference_id, detection_id
		in reference_owner.items()
	}

	selected = dict(sorted(selected.items()))

	unmatched = sorted(
		set(detection_ids) - set(selected)
	)

	if len(set(selected.values())) != len(selected):
		raise RuntimeError("One-to-one invariant violated")

	if any(
		g not in adjacency[d]
		for d, g in selected.items()
	):
		raise RuntimeError("Eligibility invariant violated")

	return {
		"assignment_version": VERSION,
		"assignment_method": (
			"DETERMINISTIC_MAXIMUM_CARDINALITY"
		),
		"selected_correspondences": selected,
		"unmatched_detection_ids": unmatched,
		"unmatched_eligible_detection_ids": [
			d for d in unmatched if adjacency[d]
		],
		"detections_without_eligible_candidates": [
			d for d in sorted(adjacency)
			if not adjacency[d]
		],
		"eligible_correspondences": adjacency,
		"matched_count": len(selected),
		"detection_count": len(detection_ids),
		"eligible_edge_count": sum(
			len(v) for v in adjacency.values()
		),
		"semantic_validation_performed": False,
		"consequence_weights_used": False,
		"treatment_information_used": False
	}
