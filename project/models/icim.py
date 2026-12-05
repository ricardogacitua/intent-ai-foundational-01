
import json

from enum import Enum
from pathlib import Path

import networkx as nx

from pydantic import BaseModel, Field

from models.intention import Intention
from models.decision import Decision
from models.gap import IntentionGap, GapStatus


class RelationType(str, Enum):

	REFINES = "refines"
	DEPENDS_ON = "depends_on"
	CONFLICTS_WITH = "conflicts_with"
	CONSTRAINS = "constrains"
	SUPPORTS = "supports"
	AFFECTS = "affects"
	RESOLVES = "resolves"


class SemanticRelation(BaseModel):

	source: str
	target: str
	relation_type: RelationType


class ICIM(BaseModel):

	task_id: str

	intentions: dict[str, Intention] = Field(
		default_factory=dict
	)

	decisions: dict[str, Decision] = Field(
		default_factory=dict
	)

	gaps: dict[str, IntentionGap] = Field(
		default_factory=dict
	)

	relationships: list[SemanticRelation] = Field(
		default_factory=list
	)

	history: list[dict] = Field(
		default_factory=list
	)

	def add_intention(self, intention: Intention):

		self.intentions[intention.id] = intention

		self.history.append({
			"event": "intention_added",
			"id": intention.id
		})

	def add_decision(self, decision: Decision):

		self.decisions[decision.id] = decision

		self.history.append({
			"event": "decision_added",
			"id": decision.id
		})

	def add_gap(self, gap: IntentionGap):

		self.gaps[gap.id] = gap

		self.history.append({
			"event": "gap_added",
			"id": gap.id
		})

	def add_relationship(
		self,
		source: str,
		target: str,
		relation_type: RelationType
	):

		known = (
			set(self.intentions)
			| set(self.decisions)
			| set(self.gaps)
		)

		if source not in known or target not in known:
			raise ValueError("Unknown graph endpoint.")

		self.relationships.append(
			SemanticRelation(
				source=source,
				target=target,
				relation_type=relation_type
			)
		)

	def open_gaps(self):

		return [
			gap for gap in self.gaps.values()
			if gap.status == GapStatus.OPEN
		]

	def confirmed_intentions(self):

		return [
			intention
			for intention in self.intentions.values()
			if intention.is_confirmed()
		]

	def to_graph(self):

		graph = nx.MultiDiGraph()

		for key, value in self.intentions.items():

			graph.add_node(
				key,
				entity_type="intention",
				**value.model_dump(mode="json")
			)

		for key, value in self.decisions.items():

			graph.add_node(
				key,
				entity_type="decision",
				**value.model_dump(mode="json")
			)

		for key, value in self.gaps.items():

			graph.add_node(
				key,
				entity_type="gap",
				**value.model_dump(mode="json")
			)

		for relation in self.relationships:

			graph.add_edge(
				relation.source,
				relation.target,
				relation=relation.relation_type.value
			)

		return graph

	def save(self, path: str | Path):

		path = Path(path)

		path.parent.mkdir(
			parents=True,
			exist_ok=True
		)

		path.write_text(
			self.model_dump_json(indent=2),
			encoding="utf-8"
		)

	@classmethod
	def load(cls, path: str | Path):

		data = json.loads(
			Path(path).read_text(encoding="utf-8")
		)

		return cls.model_validate(data)
