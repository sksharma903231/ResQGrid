"""Frozen directed nonnegative graph; Dijkstra (RQ-07, ADR-005)."""
from heapq import heappop, heappush
from .domain import Edge, DomainError


def shortest_path(nodes: tuple[str, ...], edges: tuple[Edge, ...], source: str, target: str) -> tuple[int, tuple[str, ...]] | None:
    if source not in nodes or target not in nodes:
        return None
    adjacency = {node: [] for node in nodes}
    for edge in edges:
        if edge.start not in adjacency or edge.end not in adjacency:
            raise DomainError("INVALID", "Graph contains an unknown vertex")
        if not edge.closed:
            adjacency[edge.start].append((edge.end, edge.cost_s))
    queue = [(0, (source,), source)]
    visited = set()
    while queue:
        cost, path, node = heappop(queue)
        if node in visited:
            continue
        visited.add(node)
        if node == target:
            return cost, path
        for end, weight in sorted(adjacency[node]):
            if end not in visited:
                heappush(queue, (cost + weight, path + (end,), end))
    return None
