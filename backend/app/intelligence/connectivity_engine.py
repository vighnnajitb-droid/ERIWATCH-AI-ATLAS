"""Graph connectivity helpers for the River Connectivity Explorer.

All relationships derive strictly from the documented conceptual schematic alignments
in `hydrology_data.py`. Hydraulic connectivity is NOT field-verified.
"""

from collections import deque
from typing import Any, Dict, List, Set

from app.intelligence.hydrology_data import RIVER_SEGMENTS

CONNECTIVITY_CAVEAT = (
    "River and channel relationships shown here represent conceptual schematic topology "
    "(`demonstration_schematic`). Hydraulic connectivity, gate operations, and live flow "
    "continuity are NOT field-verified."
)


def compute_lake_connectivity(water_body_id: str, wb_name_map: Dict[str, str]) -> Dict[str, Any]:
    """Return direct and transitive conceptual river/lake connections for a given water body."""
    connected_segments: List[Dict[str, Any]] = []
    connected_river_ids: Set[str] = set()
    connected_wb_ids: Set[str] = set()

    # Build adjacency graph: wb_id -> list of (other_wb_id, segment_id, segment_name)
    adj: Dict[str, List[Dict[str, str]]] = {}
    for seg in RIVER_SEGMENTS:
        ids = seg["connected_water_body_ids"]
        for a in ids:
            for b in ids:
                if a != b:
                    adj.setdefault(a, []).append({
                        "to": b,
                        "segment_id": seg["id"],
                        "segment_name": seg["name"],
                        "segment_type": seg["segment_type"],
                    })

    for seg in RIVER_SEGMENTS:
        if water_body_id in seg["connected_water_body_ids"]:
            connected_river_ids.add(seg["id"])
            role = "inflow_or_outflow_schematic"
            if water_body_id in seg.get("upstream_ref", ""):
                role = "upstream_source"
            elif water_body_id in seg.get("downstream_ref", ""):
                role = "downstream_sink"
            elif len(seg["connected_water_body_ids"]) > 1:
                idx = seg["connected_water_body_ids"].index(water_body_id)
                role = (
                    "upstream_source"
                    if idx == 0
                    else ("downstream_sink" if idx == len(seg["connected_water_body_ids"]) - 1 else "intermediate_linked")
                )

            other_ids = [oid for oid in seg["connected_water_body_ids"] if oid != water_body_id]
            for oid in other_ids:
                connected_wb_ids.add(oid)

            connected_segments.append({
                "id": seg["id"],
                "name": seg["name"],
                "segment_type": seg["segment_type"],
                "role_relative_to_selected": role,
                "upstream_ref": seg["upstream_ref"],
                "downstream_ref": seg["downstream_ref"],
                "flow_status": seg["flow_status"],
                "data_source_type": seg["data_source_type"],
                "connected_water_bodies": [
                    {"id": oid, "name": wb_name_map.get(oid, oid)} for oid in other_ids
                ],
            })

    # BFS shortest conceptual paths to every reachable water body
    paths: List[Dict[str, Any]] = []
    visited = {water_body_id}
    queue = deque([(water_body_id, [wb_name_map.get(water_body_id, water_body_id)], [])])
    while queue:
        curr, node_names, via_segs = queue.popleft()
        for edge in adj.get(curr, []):
            nxt = edge["to"]
            if nxt in visited:
                continue
            visited.add(nxt)
            new_nodes = node_names + [wb_name_map.get(nxt, nxt)]
            new_segs = via_segs + [edge["segment_id"]]
            paths.append({
                "from_id": water_body_id,
                "to_id": nxt,
                "to_name": wb_name_map.get(nxt, nxt),
                "hops": len(new_segs),
                "node_path": new_nodes,
                "via_segments": new_segs,
                "status": "conceptual_schematic_only",
            })
            queue.append((nxt, new_nodes, new_segs))

    return {
        "water_body_id": water_body_id,
        "water_body_name": wb_name_map.get(water_body_id, water_body_id),
        "connected_river_ids": sorted(connected_river_ids),
        "connected_water_body_ids": sorted(connected_wb_ids),
        "connected_segments": connected_segments,
        "connectivity_paths": paths,
        "has_linked_water_bodies": len(connected_wb_ids) > 0,
        "data_source_type": "demonstration_schematic",
        "caveat": CONNECTIVITY_CAVEAT,
    }
