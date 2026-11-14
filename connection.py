"""Connection model for the drone routing system.

This module defines the :class:`Connection` class, a Pydantic model
representing a bidirectional link between two zones. Each connection has a
maximum capacity (number of drones that can transit through it
simultaneously) and keeps track of the drones currently crossing it.
"""

from pydantic import BaseModel, Field


class Connection(BaseModel):
    """Represents a bidirectional connection between two zones.

    A connection links two zones and can be transited by a limited number of
    drones at the same time, bounded by ``max_link_capacity``.

    Attributes:
        zone1_name: Name of the first zone of the connection.
        zone2_name: Name of the second zone of the connection.
        max_link_capacity: Maximum number of drones allowed to transit
            through the connection simultaneously.
        drones_in_transit: Set of identifiers of the drones currently
            transiting through the connection.
    """

    zone1_name: str
    zone2_name: str
    max_link_capacity: int = 1
    drones_in_transit: set[int] = Field(default_factory=set)

    def is_full(self) -> bool:
        """Check whether the connection has reached its maximum capacity.

        Returns:
            ``True`` if the number of drones in transit is greater than or
            equal to ``max_link_capacity``, ``False`` otherwise.
        """
        if len(self.drones_in_transit) >= self.max_link_capacity:
            return True
        return False

    def add_drone(self, drone_id: int) -> None:
        """Add a drone to the connection's set of drones in transit.

        Args:
            drone_id: Identifier of the drone to add.

        Raises:
            ValueError: If the connection is already full.
        """
        if self.is_full():
            raise ValueError(
                    f"Connection {self.zone1_name}- "
                    f"{self.zone2_name} is full"
            )
        self.drones_in_transit.add(drone_id)

    def remove_drone(self, drone_id: int) -> None:
        """Remove a drone from the connection's set of drones in transit.

        If the drone is not present, the call is a no-op.

        Args:
            drone_id: Identifier of the drone to remove.
        """
        self.drones_in_transit.discard(drone_id)

    def get_other_zone(self, current_zone: str) -> str:
        """Return the zone at the opposite end of the connection.

        Args:
            current_zone: Name of the zone the drone is currently located at.
                Must be one of the two zones of the connection.

        Returns:
            The name of the other zone of the connection.

        Raises:
            ValueError: If ``current_zone`` is not one of the two zones of
                the connection.
        """
        if current_zone == self.zone1_name:
            return self.zone2_name
        if current_zone == self.zone2_name:
            return self.zone1_name
        raise ValueError(
                f"Current zone {current_zone} not in connection "
                f"{self.zone1_name}-{self.zone2_name}"
        )

    def connects(self, zone_name: str) -> bool:
        """Return whether the connection is attached to the given zone.

        Args:
            zone_name: Name of the zone to test.

        Returns:
            ``True`` if the zone is one of the two zones of the connection,
            ``False`` otherwise.
        """
        return zone_name in (self.zone1_name, self.zone2_name)
