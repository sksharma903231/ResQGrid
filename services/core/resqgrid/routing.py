"""Frozen directed nonnegative graph; Dijkstra (RQ-07, ADR-005)."""
from functools import lru_cache
from heapq import heappop, heappush
from .domain import Edge, DomainError


def shortest_path(nodes: tuple[str, ...], edges: tuple[Edge, ...], source: str, target: str) -> tuple[int, tuple[str, ...]] | None:
    if isinstance(edges, RoadIndex):
        return edges.route(source, target)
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

class RoadIndex:
    """Immutable directed road adjacency with bounded cached trees for fleet origins."""
    def __init__(self, nodes, edges):
        self.edges = tuple(edges)
        self.tree = lru_cache(maxsize=6)(self._tree)
        self.alternate = lru_cache(maxsize=32)(self._alternate)
        self.costs = {(e.start, e.end): e.cost_s for e in self.edges}
        self.adjacency = {n: [] for n in nodes}
        for edge in self.edges:
            if not edge.closed:
                self.adjacency[edge.start].append((edge.end, edge.cost_s))

    def __iter__(self):
        return iter(self.edges)

    def _tree(self, source):
        costs, previous, queue = {source: 0}, {}, [(0, source)]
        while queue:
            cost, node = heappop(queue)
            if cost != costs[node]:
                continue
            for end, weight in self.adjacency[node]:
                next_cost = cost + weight
                if next_cost < costs.get(end, float("inf")):
                    costs[end], previous[end] = next_cost, node
                    heappush(queue, (next_cost, end))
        return costs, previous

    def route(self, source, target):
        if source not in self.adjacency or target not in self.adjacency:
            return None
        costs, previous = self.tree(source)
        if target not in costs:
            return None
        path = [target]
        while path[-1] != source:
            path.append(previous[path[-1]])
        return costs[target], tuple(reversed(path))

    def _alternate(self, source, target):
        """Find a materially different directed route and report its unpenalized travel time."""
        primary = self.route(source, target)
        if primary is None or len(primary[1]) < 3:
            return None
        primary_cost, path = primary
        primary_edges = set(zip(path, path[1:]))
        distances, previous, queue = {source: 0}, {}, [(0, source)]
        while queue:
            cost, node = heappop(queue)
            if cost != distances[node]:
                continue
            if node == target:
                break
            for end, weight in self.adjacency[node]:
                next_cost = cost + weight * (3 if (node, end) in primary_edges else 1)
                if next_cost < distances.get(end, float("inf")):
                    distances[end], previous[end] = next_cost, node
                    heappush(queue, (next_cost, end))
        if target not in previous:
            return None
        result = [target]
        while result[-1] != source:
            result.append(previous[result[-1]])
        result.reverse()
        pairs = tuple(zip(result, result[1:]))
        total = sum(self.costs[pair] for pair in pairs)
        shared = sum(self.costs[pair] for pair in pairs if pair in primary_edges)
        if total > primary_cost * 1.6 or shared >= primary_cost * .9:
            return None
        return total, tuple(result)
