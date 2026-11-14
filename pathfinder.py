"""Pathfinding utilities for the drone routing system.

This module defines the :class:`Pathfinder` class, which computes paths
between zones of a :class:`Network` using Dijkstra's algorithm. It supports
weighted movement costs (with priority zones being cheaper), per-edge
penalties to favor alternative paths, and the computation of several
distinct shortest paths between two zones.
"""

import heapq
from network import Network
from zone import Zone


class Pathfinder:
    """Compute shortest paths between zones in a network.

    The pathfinder wraps Dijkstra's algorithm and adapts the movement cost of
    each zone based on its type (priority zones get a slight discount). Edge
    penalties can be provided to discourage the algorithm from reusing some
    edges, which is used to find multiple distinct paths.

    Attributes:
        network: The :class:`Network` on which paths are computed.
    """

    def __init__(self, network: Network) -> None:
        """Initialize the pathfinder with the given network.

        Args:
            network: The :class:`Network` used to look up zones, neighbors,
                and movement costs.
        """
        self.network = network

    def get_cost(self, zone: Zone) -> float:
        """Return the effective movement cost of entering a zone.

        The base cost comes from :meth:`Zone.get_movement_cost`. Priority
        zones receive a small discount (``-0.1``) so that, all else being
        equal, paths through them are preferred.

        Args:
            zone: The zone whose movement cost is requested.

        Returns:
            The effective cost as a float.
        """
        base_cost = zone.get_movement_cost()
        if zone.zone_type == "priority":
            return base_cost - 0.1
        return base_cost

    def find_shortest_path(
        self, start: str, end: str,
        penalties: dict[tuple[str, str], float] | None = None
    ) -> list[str] | None:
        """Find the shortest path from ``start`` to ``end``.

        Uses Dijkstra's algorithm. Blocked zones are skipped. Each edge cost
        can be multiplied by a per-edge penalty provided in ``penalties``,
        where keys are normalized ``(min_name, max_name)`` tuples.

        Args:
            start: Name of the starting zone.
            end: Name of the destination zone.
            penalties: Optional mapping from normalized edge (as a sorted
                ``(zone_a, zone_b)`` tuple) to a multiplicative penalty. If
                ``None``, an empty mapping is used (no penalty).

        Returns:
            The list of zone names forming the shortest path from ``start``
            to ``end``, or ``None`` if no path exists. If ``start == end``,
            returns ``[start]``.
        """
        if penalties is None:
            penalties = {}

        dist: dict[str, float] = {
            node: float('inf') for node in self.network.zones
        }
        dist[start] = 0.0
        predecessors: dict[str, str] = {}
        heap: list[tuple[float, str]] = [(0.0, start)]

        if start == end:
            return [start]

        while heap:
            current_dist, current_node = heapq.heappop(heap)

            if current_dist > dist[current_node]:
                continue

            if current_node == end:
                break

            for neighbor in self.network.get_neighbors(current_node):
                if not neighbor.is_accessible():
                    continue
                cost = self.get_cost(neighbor)
                a, b = sorted([current_node, neighbor.name])
                edge = (a, b)
                cost = cost * penalties.get(edge, 1.0)
                new_dist = current_dist + cost
                if new_dist < dist[neighbor.name]:
                    dist[neighbor.name] = new_dist
                    predecessors[neighbor.name] = current_node
                    heapq.heappush(heap, (new_dist, neighbor.name))

        if end not in predecessors:
            return None

        path: list[str] = []
        current = end
        while current != start:
            path.append(current)
            current = predecessors[current]
        path.append(start)
        path.reverse()

        return path

    def find_multiple_paths(self,
                            start: str,
                            end: str, k: int = 3) -> list[list[str]]:
        """Find up to ``k`` distinct paths from ``start`` to ``end``.

        This method iteratively runs :meth:`find_shortest_path`. After each
        successful path, the penalty of every edge used by that path is
        multiplied by ``10.0`` so the next iteration tends to produce a
        different path. The search stops early if no new path is found or if
        a path repeats one already discovered.

        Args:
            start: Name of the starting zone.
            end: Name of the destination zone.
            k: Maximum number of distinct paths to return. Defaults to ``3``.

        Returns:
            A list of up to ``k`` distinct paths, each represented as a list
            of zone names. May contain fewer than ``k`` paths (including
            zero) if fewer distinct paths exist.
        """
        penalties: dict[tuple[str, str], float] = {}
        paths: list[list[str]] = []
        for _ in range(k):
            path = self.find_shortest_path(start, end, penalties)
            if path is None:
                break
            if path in paths:
                break
            paths.append(path)
            for i in range(len(path) - 1):
                a, b = sorted([path[i], path[i + 1]])
                edge = (a, b)
                penalties[edge] = penalties.get(edge, 1.0) * 10.0
        return paths
