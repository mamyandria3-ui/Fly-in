"""Drone model for the drone routing system.

This module defines the :class:`Drone` class, a Pydantic model representing a
drone navigating through the map. A drone has a current location (either a
zone name or a connection while in transit), an optional path to follow, and
a status tracking its progression (waiting, in transit, or delivered).
"""

from pydantic import BaseModel, Field
from connection import Connection


class Drone(BaseModel):
    """Represents a drone navigating on the map.

    A drone moves along a path of zones, possibly transiting through
    connections between zones. Its status reflects whether it is waiting in
    a zone, currently crossing a connection, or has reached its destination.

    Attributes:
        drone_id: Unique identifier of the drone.
        current_location: Either the name of the zone the drone is currently
            in, or the :class:`Connection` it is currently transiting.
        path: Ordered list of zone names the drone still has to visit.
        status: Current status of the drone. One of ``"waiting"``,
            ``"in_transit"`` or ``"delivered"``.
        turns_in_transit: Number of remaining turns before the drone reaches
            the other end of the connection it is currently transiting.
        arrival_turn: Turn number at which the drone was delivered, or ``-1``
            if it has not been delivered yet.
        path_original: Original list of zone names forming the initial path
            assigned to the drone.
    """

    drone_id: int
    current_location: str | Connection
    path: list[str] = Field(default_factory=list)
    status: str = "waiting"
    turns_in_transit: int = 0
    arrival_turn: int = -1
    path_original: list[str] = Field(default_factory=list)

    def is_delivered(self) -> bool:
        """Return whether the drone has reached its destination.

        Returns:
            ``True`` if the drone's status is ``"delivered"``,
            ``False`` otherwise.
        """
        return self.status == "delivered"

    def is_in_transit(self) -> bool:
        """Return whether the drone is currently transiting a connection.

        Returns:
            ``True`` if the drone's status is ``"in_transit"``,
            ``False`` otherwise.
        """
        return self.status == "in_transit"

    def get_next_destination(self) -> str | None:
        """Return the next zone the drone has to reach.

        Returns:
            The name of the next zone in the drone's path, or ``None`` if the
            path is empty.
        """
        if not self.path:
            return None
        return self.path[0]

    def advance_path(self) -> None:
        """Remove the first zone from the drone's remaining path.

        If the path is already empty, the call is a no-op.
        """
        if self.path:
            self.path.pop(0)

    def move_to_zone(self, zone_name: str) -> None:
        """Place the drone in a zone and reset its transit state.

        Sets the drone's current location to the given zone, marks its status
        as ``"waiting"``, and resets the number of turns spent in transit.

        Args:
            zone_name: Name of the zone the drone moves into.
        """
        self.current_location = zone_name
        self.status = "waiting"
        self.turns_in_transit = 0

    def start_transit(self, connection: Connection, turns: int) -> None:
        """Start transiting a connection.

        Sets the drone's current location to the given connection, marks its
        status as ``"in_transit"``, and records how many turns the crossing
        will take.

        Args:
            connection: Connection the drone starts transiting.
            turns: Number of turns required to cross the connection.
        """
        self.current_location = connection
        self.status = "in_transit"
        self.turns_in_transit = turns

    def update_transit(self) -> bool:
        """Decrease the remaining transit time by one turn.

        Returns:
            ``True`` if the transit is finished after this update (i.e. no
            remaining turns), ``False`` otherwise.
        """
        if self.turns_in_transit > 0:
            self.turns_in_transit -= 1
        return self.turns_in_transit == 0

    def mark_delivered(self, turn: int) -> None:
        """Mark the drone as delivered at the given turn.

        Args:
            turn: Turn number at which the drone reached its destination.
        """
        self.status = "delivered"
        self.arrival_turn = turn
