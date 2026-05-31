import json
import logging
from typing import List, Dict, Any, Optional, Set, Tuple
from dataclasses import dataclass, field, asdict
from enum import Enum

logger = logging.getLogger(__name__)


class ConflictType(str, Enum):
    UNIFORM_BINDING_CONFLICT = "uniform_binding_conflict"
    UNIFORM_LAYOUT_CONFLICT = "uniform_layout_conflict"
    INPUT_OUTPUT_MISMATCH = "input_output_mismatch"
    DESCRIPTOR_SET_CONFLICT = "descriptor_set_conflict"
    STORAGE_BUFFER_CONFLICT = "storage_buffer_conflict"


class ConflictSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class ConflictDetail:
    conflict_type: ConflictType
    severity: ConflictSeverity
    description: str
    program_ids: List[int]
    binding: Optional[int] = None
    descriptor_set: Optional[int] = None
    variable_name: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GraphNode:
    id: int
    name: str
    has_conflict: bool
    conflict_types: List[str] = field(default_factory=list)
    current_version: Optional[int] = None
    entry_points: List[str] = field(default_factory=list)
    highlight: str = "normal"


@dataclass
class GraphEdge:
    source: int
    target: int
    edge_type: str
    conflicts: List[ConflictDetail] = field(default_factory=list)
    label: str = ""


@dataclass
class DependencyGraph:
    nodes: List[GraphNode] = field(default_factory=list)
    edges: List[GraphEdge] = field(default_factory=list)
    conflicts: List[ConflictDetail] = field(default_factory=list)
    summary: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "nodes": [asdict(n) for n in self.nodes],
            "edges": [
                {
                    "source": e.source,
                    "target": e.target,
                    "edge_type": e.edge_type,
                    "label": e.label,
                    "conflicts": [asdict(c) for c in e.conflicts]
                }
                for e in self.edges
            ],
            "conflicts": [asdict(c) for c in self.conflicts],
            "summary": self.summary
        }


class DependencyAnalyzer:

    def __init__(self):
        self._program_metadatas: Dict[int, Dict[str, Any]] = {}
        self._program_infos: Dict[int, Dict[str, Any]] = {}

    def add_program(self, program_id: int, program_name: str, program_info: Dict[str, Any], metadata: Dict[str, Any]):
        self._program_metadatas[program_id] = metadata
        self._program_infos[program_id] = {
            "id": program_id,
            "name": program_name,
            **program_info
        }

    def clear(self):
        self._program_metadatas.clear()
        self._program_infos.clear()

    def analyze(self) -> DependencyGraph:
        graph = DependencyGraph()

        binding_map: Dict[Tuple[int, int], List[Dict[str, Any]]] = {}
        uniform_map: Dict[Tuple[int, int, str], List[Dict[str, Any]]] = {}

        for pid, metadata in self._program_metadatas.items():
            info = self._program_infos[pid]
            current_version = info.get("current_version_id")
            name = info.get("name", f"program_{pid}")
            entry_points = [ep.get("name", "") for ep in metadata.get("entry_points", [])]

            has_conflict = False
            conflict_types: Set[str] = set()

            for uniform in metadata.get("uniforms", []):
                binding = uniform.get("binding")
                desc_set = uniform.get("set")
                var_name = uniform.get("name", "unknown")
                var_type = uniform.get("type", "unknown")

                if binding is not None and desc_set is not None:
                    key = (desc_set, binding)
                    entry = {
                        "program_id": pid,
                        "program_name": name,
                        "variable_name": var_name,
                        "variable_type": var_type,
                        "binding": binding,
                        "descriptor_set": desc_set
                    }
                    if key not in binding_map:
                        binding_map[key] = []
                    binding_map[key].append(entry)

                    type_key = (desc_set, binding, var_name)
                    if type_key not in uniform_map:
                        uniform_map[type_key] = []
                    uniform_map[type_key].append(entry)

            for sb in metadata.get("storage_buffers", []):
                binding = sb.get("binding")
                desc_set = sb.get("set")
                var_name = sb.get("name", "unknown")

                if binding is not None and desc_set is not None:
                    key = (desc_set, binding)
                    entry = {
                        "program_id": pid,
                        "program_name": name,
                        "variable_name": var_name,
                        "variable_type": sb.get("type", "unknown"),
                        "binding": binding,
                        "descriptor_set": desc_set,
                        "is_storage_buffer": True
                    }
                    if key not in binding_map:
                        binding_map[key] = []
                    binding_map[key].append(entry)

            graph.nodes.append(GraphNode(
                id=pid,
                name=name,
                has_conflict=has_conflict,
                conflict_types=list(conflict_types),
                current_version=current_version,
                entry_points=entry_points,
                highlight="normal"
            ))

        for key, entries in binding_map.items():
            if len(entries) <= 1:
                continue

            desc_set, binding_val = key
            program_ids = list(set(e["program_id"] for e in entries))

            has_type_conflict = False
            has_name_conflict = False
            types_seen: Dict[str, List[int]] = {}
            for e in entries:
                t = e["variable_type"]
                if t not in types_seen:
                    types_seen[t] = []
                types_seen[t].append(e["program_id"])

            if len(types_seen) > 1:
                has_type_conflict = True

            names_for_key = [e["variable_name"] for e in entries]
            if len(set(names_for_key)) > 1:
                has_name_conflict = True

            if has_type_conflict:
                conflict = ConflictDetail(
                    conflict_type=ConflictType.UNIFORM_BINDING_CONFLICT,
                    severity=ConflictSeverity.ERROR,
                    description=f"Binding conflict at set={desc_set}, binding={binding_val}: different types across programs ({', '.join(f'{t}(programs={pids})' for t, pids in types_seen.items())})",
                    program_ids=program_ids,
                    binding=binding_val,
                    descriptor_set=desc_set,
                    variable_name=", ".join(names_for_key),
                    details={"types": list(types_seen.keys()), "entries": entries}
                )
                graph.conflicts.append(conflict)

                for pid in program_ids:
                    for node in graph.nodes:
                        if node.id == pid:
                            node.has_conflict = True
                            node.conflict_types.append(ConflictType.UNIFORM_BINDING_CONFLICT.value)
                            node.highlight = "red"

            elif has_name_conflict:
                conflict = ConflictDetail(
                    conflict_type=ConflictType.UNIFORM_LAYOUT_CONFLICT,
                    severity=ConflictSeverity.WARNING,
                    description=f"Uniform layout warning at set={desc_set}, binding={binding_val}: same binding but different variable names ({', '.join(names_for_key)})",
                    program_ids=program_ids,
                    binding=binding_val,
                    descriptor_set=desc_set,
                    variable_name=", ".join(names_for_key),
                    details={"entries": entries}
                )
                graph.conflicts.append(conflict)

                for pid in program_ids:
                    for node in graph.nodes:
                        if node.id == pid:
                            node.has_conflict = True
                            if ConflictType.UNIFORM_BINDING_CONFLICT.value not in node.conflict_types:
                                node.highlight = "yellow"

        self._build_pipeline_edges(graph)

        for conflict in graph.conflicts:
            pids = list(set(conflict.program_ids))
            if len(pids) >= 2:
                existing_edge = None
                for edge in graph.edges:
                    if edge.source == pids[0] and edge.target == pids[1]:
                        existing_edge = edge
                        break

                if existing_edge:
                    existing_edge.conflicts.append(conflict)
                    existing_edge.label = self._build_edge_label(existing_edge.conflicts)
                else:
                    edge = GraphEdge(
                        source=pids[0],
                        target=pids[1],
                        edge_type="conflict",
                        conflicts=[conflict],
                        label=self._build_edge_label([conflict])
                    )
                    graph.edges.append(edge)

        error_count = sum(1 for c in graph.conflicts if c.severity == ConflictSeverity.ERROR)
        warning_count = sum(1 for c in graph.conflicts if c.severity == ConflictSeverity.WARNING)
        conflict_programs = set()
        for c in graph.conflicts:
            conflict_programs.update(c.program_ids)

        graph.summary = {
            "total_programs": len(self._program_metadatas),
            "total_conflicts": len(graph.conflicts),
            "error_count": error_count,
            "warning_count": warning_count,
            "conflicting_programs": len(conflict_programs),
            "conflict_free": len(graph.conflicts) == 0
        }

        return graph

    def _build_pipeline_edges(self, graph: DependencyGraph):
        programs_by_stage: Dict[str, List[Tuple[int, Dict[str, Any]]]] = {}

        for pid, metadata in self._program_metadatas.items():
            for ep in metadata.get("entry_points", []):
                model = ep.get("execution_model", "Unknown")
                if model not in programs_by_stage:
                    programs_by_stage[model] = []
                programs_by_stage[model].append((pid, metadata))

        pipeline_order = ["Vertex", "TessellationControl", "TessellationEvaluation", "Geometry", "Fragment"]
        compute_stages = ["GLCompute", "Kernel", "TaskNV", "MeshNV"]

        for i in range(len(pipeline_order) - 1):
            source_stage = pipeline_order[i]
            target_stage = pipeline_order[i + 1]

            if source_stage not in programs_by_stage or target_stage not in programs_by_stage:
                continue

            for source_pid, source_meta in programs_by_stage[source_stage]:
                source_outputs = {v.get("name"): v for v in source_meta.get("outputs", []) if v.get("name")}
                for target_pid, target_meta in programs_by_stage[target_stage]:
                    target_inputs = {v.get("name"): v for v in target_meta.get("inputs", []) if v.get("name")}

                    has_match = bool(set(source_outputs.keys()) & set(target_inputs.keys()))
                    has_mismatch = False
                    mismatch_details = []

                    for common_name in set(source_outputs.keys()) & set(target_inputs.keys()):
                        src_type = source_outputs[common_name].get("type", "unknown")
                        tgt_type = target_inputs[common_name].get("type", "unknown")
                        if src_type != tgt_type and src_type != "unknown" and tgt_type != "unknown":
                            has_mismatch = True
                            mismatch_details.append({
                                "name": common_name,
                                "source_type": src_type,
                                "target_type": tgt_type
                            })

                    if has_match or has_mismatch:
                        conflicts = []
                        if has_mismatch:
                            mismatch_strs = []
                            for d in mismatch_details:
                                mismatch_strs.append(f"{d['name']}({d['source_type']}!={d['target_type']})")
                            conflict = ConflictDetail(
                                conflict_type=ConflictType.INPUT_OUTPUT_MISMATCH,
                                severity=ConflictSeverity.ERROR,
                                description=f"Type mismatch between {source_stage} and {target_stage}: {', '.join(mismatch_strs)}",
                                program_ids=[source_pid, target_pid],
                                details={"mismatches": mismatch_details}
                            )
                            graph.conflicts.append(conflict)
                            conflicts.append(conflict)

                            for node in graph.nodes:
                                if node.id in (source_pid, target_pid):
                                    node.has_conflict = True
                                    node.conflict_types.append(ConflictType.INPUT_OUTPUT_MISMATCH.value)
                                    node.highlight = "red"

                        existing = any(
                            e.source == source_pid and e.target == target_pid
                            for e in graph.edges
                        )
                        if not existing:
                            graph.edges.append(GraphEdge(
                                source=source_pid,
                                target=target_pid,
                                edge_type="pipeline",
                                conflicts=conflicts,
                                label=f"{source_stage}→{target_stage}" + (" ⚠" if has_mismatch else "")
                            ))

    def _build_edge_label(self, conflicts: List[ConflictDetail]) -> str:
        types = set(c.conflict_type.value for c in conflicts)
        labels = []
        for t in types:
            if t == ConflictType.UNIFORM_BINDING_CONFLICT.value:
                labels.append("binding冲突")
            elif t == ConflictType.UNIFORM_LAYOUT_CONFLICT.value:
                labels.append("layout不匹配")
            elif t == ConflictType.INPUT_OUTPUT_MISMATCH.value:
                labels.append("IO类型不匹配")
            else:
                labels.append(t)
        return ", ".join(labels)

    def predict_hot_reload_conflicts(
        self,
        target_program_id: int,
        new_metadata: Dict[str, Any],
        all_programs: Dict[int, Tuple[str, Dict[str, Any], Dict[str, Any]]]
    ) -> Dict[str, Any]:
        original_metadata = self._program_metadatas.get(target_program_id, {})

        saved_metadata = dict(self._program_metadatas)
        saved_infos = dict(self._program_infos)

        self._program_metadatas[target_program_id] = new_metadata

        graph = self.analyze()

        self._program_metadatas = saved_metadata
        self._program_infos = saved_infos

        related_conflicts = [
            c for c in graph.conflicts
            if target_program_id in c.program_ids
        ]

        error_count = sum(1 for c in related_conflicts if c.severity == ConflictSeverity.ERROR)
        warning_count = sum(1 for c in related_conflicts if c.severity == ConflictSeverity.WARNING)

        return {
            "program_id": target_program_id,
            "dry_run": True,
            "would_introduce_conflicts": len(related_conflicts) > 0,
            "new_conflict_count": len(related_conflicts),
            "error_count": error_count,
            "warning_count": warning_count,
            "conflicts": [asdict(c) for c in related_conflicts],
            "safe_to_update": error_count == 0,
            "original_binding_summary": self._summarize_bindings(original_metadata),
            "new_binding_summary": self._summarize_bindings(new_metadata),
            "binding_changes": self._diff_bindings(original_metadata, new_metadata)
        }

    def _summarize_bindings(self, metadata: Dict[str, Any]) -> List[Dict[str, Any]]:
        summary = []
        for u in metadata.get("uniforms", []):
            if u.get("binding") is not None:
                summary.append({
                    "name": u.get("name"),
                    "binding": u.get("binding"),
                    "set": u.get("set"),
                    "type": u.get("type")
                })
        for sb in metadata.get("storage_buffers", []):
            if sb.get("binding") is not None:
                summary.append({
                    "name": sb.get("name"),
                    "binding": sb.get("binding"),
                    "set": sb.get("set"),
                    "type": sb.get("type"),
                    "is_storage_buffer": True
                })
        return summary

    def _diff_bindings(self, old_meta: Dict[str, Any], new_meta: Dict[str, Any]) -> Dict[str, Any]:
        old_bindings = {}
        for u in old_meta.get("uniforms", []):
            key = (u.get("set"), u.get("binding"))
            if key[0] is not None and key[1] is not None:
                old_bindings[key] = u
        for sb in old_meta.get("storage_buffers", []):
            key = (sb.get("set"), sb.get("binding"))
            if key[0] is not None and key[1] is not None:
                old_bindings[key] = sb

        new_bindings = {}
        for u in new_meta.get("uniforms", []):
            key = (u.get("set"), u.get("binding"))
            if key[0] is not None and key[1] is not None:
                new_bindings[key] = u
        for sb in new_meta.get("storage_buffers", []):
            key = (sb.get("set"), sb.get("binding"))
            if key[0] is not None and key[1] is not None:
                new_bindings[key] = sb

        added = []
        removed = []
        modified = []

        for key, val in new_bindings.items():
            if key not in old_bindings:
                added.append({"set": key[0], "binding": key[1], "variable": val.get("name"), "type": val.get("type")})
            elif val.get("type") != old_bindings[key].get("type"):
                modified.append({
                    "set": key[0], "binding": key[1],
                    "old_type": old_bindings[key].get("type"),
                    "new_type": val.get("type"),
                    "variable": val.get("name")
                })

        for key, val in old_bindings.items():
            if key not in new_bindings:
                removed.append({"set": key[0], "binding": key[1], "variable": val.get("name"), "type": val.get("type")})

        return {
            "added": added,
            "removed": removed,
            "modified": modified,
            "has_changes": bool(added or removed or modified)
        }


dependency_analyzer = DependencyAnalyzer()
