"""Network model for the drone routing system.

This module defines the :class:`Network` class, which represents the full
graph of the map: its zones, the connections between them (edges), the
adjacency list used for graph traversal, and the simulation parameters such
as the number of drones and the start and end hubs.
"""

from zone import Zone
from connection import Connection


class Network:
    """Represents the graph of zones and connections of the map.

    The network stores all zones indexed by name, all connections as a list,
    and an adjacency list mapping each zone name to the connections attached
    to it. It also holds global simulation parameters: the number of drones,
    the start hub name, and the end hub name.

    Attributes:
        zones: Mapping from zone name to the corresponding :class:`Zone`.
        connections: List of all connections in the network.
        adjacency_list: Mapping from zone name to the list of connections
            attached to that zone.
        nb_drones: Number of drones to simulate.
        start_hub_name: Name of the start zone (where drones begin).
        end_hub_name: Name of the end zone (where drones must be delivered).
    """

    def __init__(self) -> None:
        """Initialize an empty network.

        Creates empty structures for zones, connections, and adjacency list,
        and initializes the simulation parameters to their default values.
        """
        self.zones: dict[str, Zone] = {}
        self.connections: list[Connection] = []
        self.adjacency_list: dict[str, list[Connection]] = {}
        self.nb_drones: int = 0
        self.start_hub_name: str = ""
        self.end_hub_name: str = ""

    def add_zone(self, zone: Zone) -> None:
        """Add a zone to the network.

        The zone is registered in the zones mapping and an empty adjacency
        entry is created for it.

        Args:
            zone: The :class:`Zone` instance to add.
        """
        self.zones[zone.name] = zone
        self.adjacency_list[zone.name] = []

    def add_connection(self, connection: Connection) -> None:
        """Add a connection to the network.

        The connection is appended to the connections list and registered in
        the adjacency list of both of its endpoint zones.

        Args:
            connection: The :class:`Connection` instance to add.
        """
        self.connections.append(connection)
        self.adjacency_list[connection.zone1_name].append(connection)
        self.adjacency_list[connection.zone2_name].append(connection)

    def get_zone(self, name: str) -> Zone:
        """Return the zone with the given name.

        Args:
            name: Name of the zone to retrieve.

        Returns:
            The :class:`Zone` instance associated with the given name.

        Raises:
            ValueError: If no zone with the given name exists in the network.
        """
        if name not in self.zones:
            raise ValueError(f"invalid zone {name}")
        return self.zones[name]

    def get_neighbors(self, zone_name: str) -> list[Zone]:
        """Return the zones directly connected to the given zone.

        Args:
            zone_name: Name of the zone whose neighbors are requested.

        Returns:
            A list of :class:`Zone` instances directly adjacent to the given
            zone through a connection.
        """
        neighbors = []
        for conn in self.adjacency_list[zone_name]:
            other_name = conn.get_other_zone(zone_name)
            neighbors.append(self.zones[other_name])
        return neighbors

    def get_connections_from(self, zone_name: str) -> list[Connection]:
        """Return the connections attached to the given zone.

        Args:
            zone_name: Name of the zone whose connections are requested.

        Returns:
            The list of :class:`Connection` instances attached to the given
            zone.
        """
        return self.adjacency_list[zone_name]

    def has_zone(self, name: str) -> bool:
        """Return whether a zone with the given name exists in the network.

        Args:
            name: Name of the zone to test.

        Returns:
            ``True`` if the zone exists in the network, ``False`` otherwise.
        """
        return name in self.zones
