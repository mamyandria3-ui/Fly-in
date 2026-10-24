from src.models.zone import Zone
from src.models.connection import Connection


class Network:
    def __init__(self) -> None:
        self.zones: dict[str, Zone] = {}
        self.connections: list[Connection] = []
        self.adjacency_list: dict[str, list[Connection]] = {}
        self.nb_drones: int = 0
        self.start_hub_name: str = ""
        self.end_hub_name: str = ""

    def add_zone(self, zone: Zone) -> None:
        self.zones[zone.name] = zone
        self.adjacency_list[zone.name] = []

    def add_connection(self, connection: Connection) -> None:
        self.connections.append(connection)
        self.adjacency_list[connection.zone1_name].append(connection)
        self.adjacency_list[connection.zone2_name].append(connection)

    def get_zone(self, name: str) -> Zone:
        if name not in self.zones:
            raise ValueError(f"invalid zone {name}")
        return self.zones[name]

    def get_neighbors(self, zone_name: str) -> list[Zone]:
        neighbors = []
        for conn in self.adjacency_list[zone_name]:
            other_name = conn.get_other_zone(zone_name)
            neighbors.append(self.zones[other_name])
        return neighbors

    def get_connections_from(self, zone_name: str) -> list[Connection]:
        return self.adjacency_list[zone_name]

    def has_zone(self, name: str) -> bool:
        return name in self.zones
