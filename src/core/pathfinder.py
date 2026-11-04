import heapq
from src.core.network import Network
from src.models.zone import Zone


class Pathfinder:
    def __init__(self, network: Network) -> None:
        self.network = network

    def get_cost(self, zone: Zone) -> float:
        base_cost = zone.get_movement_cost()
        if zone.zone_type == "priority":
            return base_cost - 0.1
        return base_cost

    def find_shortest_path(
        self, start: str, end: str,
        penalties: dict[tuple[str, str], float] | None = None
    ) -> list[str] | None:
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
