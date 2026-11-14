"""Zone model for the drone routing system.

This module defines the :class:`Zone` class, a Pydantic model representing a
zone on the map where drones can move, wait, or be blocked. Each zone has a
capacity (except the start and end zones), a movement cost depending on its
type, and tracks the drones currently located inside it.
"""

from pydantic import BaseModel, Field


class Zone(BaseModel):
    """Represents a zone on the map.

    A zone is characterized by its position, its type (which impacts the
    movement cost and accessibility), and its capacity in terms of drones.
    The start and end zones are treated specially: they can never be
    considered full.

    Attributes:
        name: Unique name identifying the zone.
        x: X coordinate of the zone on the map.
        y: Y coordinate of the zone on the map.
        zone_type: Type of the zone. One of ``"normal"``, ``"priority"``,
            ``"restricted"`` or ``"blocked"``.
        color: Display color of the zone (used for visualization).
        max_drones: Maximum number of drones allowed in the zone
            simultaneously (ignored for start and end zones).
        zone_kind: Kind of the zone. One of ``"regular"``, ``"start"`` or
            ``"end"``.
        current_drones: Set of identifiers of the drones currently in the zone.
    """

    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str = "none"
    max_drones: int = 1
    zone_kind: str = "regular"
    current_drones: set[int] = Field(default_factory=set)

    def is_full(self) -> bool:
        """Check whether the zone has reached its maximum capacity.

        Start and end zones are never considered full, regardless of the
        number of drones they contain.

        Returns:
            ``True`` if the zone is at or above its maximum capacity,
            ``False`` otherwise (or if the zone is a start/end zone).
        """
        if self.zone_kind in ("start", "end"):
            return False
        if len(self.current_drones) >= self.max_drones:
            return True
        return False

    def add_drone(self, drone_id: int) -> None:
        """Add a drone to the zone.

        Args:
            drone_id: Identifier of the drone to add.

        Raises:
            ValueError: If the zone is already full.
        """
        if self.is_full():
            raise ValueError(f"Zone '{self.name}' is full")
        self.current_drones.add(drone_id)

    def remove_drone(self, drone_id: int) -> None:
        """Remove a drone from the zone.

        If the drone is not present in the zone, the call is a no-op.

        Args:
            drone_id: Identifier of the drone to remove.
        """
        self.current_drones.discard(drone_id)

    def get_movement_cost(self) -> int | float:
        """Return the cost of moving into this zone.

        The cost depends on the zone type:

        - ``"normal"`` and ``"priority"``: ``1``
        - ``"restricted"``: ``2``
        - ``"blocked"``: ``float('inf')`` (movement is impossible)

        Returns:
            The movement cost associated with the zone type.

        Raises:
            ValueError: If the zone type is unknown.
        """
        if self.zone_type in ("normal", "priority"):
            return 1
        elif self.zone_type == "restricted":
            return 2
        elif self.zone_type == "blocked":
            return float('inf')
        raise ValueError(f"Unknown Zone type: {self.zone_type}.")

    def is_accessible(self) -> bool:
        """Return whether the zone can be entered.

        A zone is accessible unless its type is ``"blocked"``.

        Returns:
            ``True`` if the zone is accessible, ``False`` otherwise.
        """
        return self.zone_type != "blocked"
