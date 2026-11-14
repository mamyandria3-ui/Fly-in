"""Turn-based simulation engine for the drone routing system.

This module defines the :class:`Simulation` class, which drives the whole
simulation: it plans the trajectory of every drone using pre-computed
reservations (to respect zone and connection capacities), then executes turn
by turn the scheduled moves, producing one output line per turn in the
required ``D<id>-<zone>`` format.
"""

from network import Network
from pathfinder import Pathfinder
from drone import Drone
from zone import Zone
from connection import Connection
from errors import FlyInError


class Simulation:
    """Drive the turn-by-turn simulation of drones on a network.

    The simulation is fully planned upfront: each drone is assigned a path
    and a turn-by-turn schedule that respects zone capacities, connection
    capacities, and the extra cost induced by restricted zones. The
    simulation then executes the schedule, updating drone and zone states
    at each turn until every drone is delivered.

    Attributes:
        network: The :class:`Network` on which the simulation runs.
        pathfinder: The :class:`Pathfinder` used to compute candidate paths.
        turns: Number of turns elapsed since the start of the simulation.
        output: One formatted string per executed turn.
        max_turns: Safety limit on the number of turns to prevent infinite
            loops.
        drones: List of :class:`Drone` instances involved in the simulation.
        scheduled_moves: Mapping from drone id to a mapping
            ``{turn: destination}`` describing the planned moves. A
            destination can be a zone name or a ``"zone1-zone2"`` connection
            identifier.
    """

    def __init__(self, network: Network, pathfinder: Pathfinder) -> None:
        """Initialize the simulation and plan all drones.

        Creates one :class:`Drone` per drone requested by the network, places
        them all in the start zone, then computes the full schedule via
        :meth:`_plan_all_drones`.

        Args:
            network: The :class:`Network` describing zones, connections, and
                parameters of the simulation.
            pathfinder: The :class:`Pathfinder` used to compute candidate
                paths between the start and end hubs.

        Raises:
            FlyInError: If no path can be found from the start hub to the end
                hub (the graph is disconnected).
        """
        self.network = network
        if 100 <= self.network.nb_drones < 1000:
            print(
                f"WARNING: {self.network.nb_drones} drones is a lot, "
                f"simulation with pygame may be slow."
            )
        self.pathfinder = pathfinder
        self.turns: int = 0
        self.output: list[str] = []
        self.max_turns: int = max(500, self.network.nb_drones * 50)
        self.drones: list[Drone] = []

        start_name = self.network.start_hub_name
        end_name = self.network.end_hub_name
        start_zone = self.network.get_zone(start_name)

        for i in range(1, self.network.nb_drones + 1):
            drone = Drone(drone_id=i, current_location=start_name)
            self.drones.append(drone)
            start_zone.add_drone(i)

        self.scheduled_moves: dict[int, dict[int, str]] = {
            i: {} for i in range(1, self.network.nb_drones + 1)
        }
        self._plan_all_drones(start_name, end_name)

    def run(self) -> list[str]:
        """Execute the full simulation until all drones are delivered.

        Repeatedly calls :meth:`_execute_turn` until every drone is
        delivered or the turn limit is reached.

        Returns:
            The list of output lines, one per executed turn.

        Raises:
            RuntimeError: If the simulation exceeds ``max_turns`` without all
                drones being delivered (possible deadlock or infinite loop).
        """
        while not self._is_finished() and self.turns < self.max_turns:
            line = self._execute_turn()
            self.output.append(line)
        if not self._is_finished():
            raise RuntimeError(
                f"Simulation exceeded maximum turns {self.max_turns}."
                f"Possible deadlock or infinite loop."
            )
        return self.output

    def _execute_turn(self) -> str:
        """Advance the simulation by one turn.

        First handles drones that are starting a scheduled move (either
        entering a zone or a connection), then handles drones that are
        currently in transit and may complete their crossing this turn.

        Returns:
            A space-separated string of formatted moves executed this turn
            (possibly empty).
        """
        line_parts: list[str] = []
        self.turns += 1

        for drone in self.drones:
            if drone.is_delivered() or drone.is_in_transit():
                continue

            action = self.scheduled_moves[drone.drone_id].get(self.turns)
            if action:
                source_zone = self.network.get_zone(
                        str(drone.current_location))
                source_zone.remove_drone(drone.drone_id)

                if "-" in action and action not in self.network.zones:
                    conn = self._find_connection(str(drone.current_location),
                                                 drone.path[0])
                    if conn:
                        conn.add_drone(drone.drone_id)
                        drone.start_transit(conn, turns=2)
                        line_parts.append(self._format_move(drone, action))
                else:
                    dest_zone = self.network.get_zone(action)
                    dest_zone.add_drone(drone.drone_id)
                    drone.move_to_zone(action)
                    drone.advance_path()

                    if action == self.network.end_hub_name:
                        drone.mark_delivered(self.turns)
                    line_parts.append(self._format_move(drone, action))

        for drone in self.drones:
            if drone.is_delivered():
                continue
            if not drone.is_in_transit():
                continue

            arrived = drone.update_transit()
            if arrived:
                dest_name = drone.path[0]
                if isinstance(drone.current_location, Connection):
                    drone.current_location.remove_drone(drone.drone_id)

                dest_zone = self.network.get_zone(dest_name)
                dest_zone.add_drone(drone.drone_id)
                drone.move_to_zone(dest_name)
                drone.advance_path()

                if dest_name == self.network.end_hub_name:
                    drone.mark_delivered(self.turns)
                line_parts.append(self._format_move(drone, dest_name))

        return " ".join(line_parts)

    def _can_enter_zone(self, zone: Zone) -> bool:
        """Return whether a drone can enter the given zone.

        Args:
            zone: The :class:`Zone` to test.

        Returns:
            ``True`` if the zone is not full, ``False`` otherwise.
        """
        return not zone.is_full()

    def _find_connection(self, zone1: str, zone2: str) -> Connection | None:
        """Return the connection linking two zones, if any.

        Args:
            zone1: Name of the first zone.
            zone2: Name of the second zone.

        Returns:
            The :class:`Connection` linking ``zone1`` and ``zone2``, or
            ``None`` if no such connection exists.
        """
        for conn in self.network.get_connections_from(zone1):
            if conn.get_other_zone(zone1) == zone2:
                return conn
        return None

    def _can_enter_connection(self, conn: Connection) -> bool:
        """Return whether a drone can enter the given connection.

        Args:
            conn: The :class:`Connection` to test.

        Returns:
            ``True`` if the connection is not full, ``False`` otherwise.
        """
        return not conn.is_full()

    def _is_finished(self) -> bool:
        """Return whether every drone has been delivered.

        Returns:
            ``True`` if all drones are delivered, ``False`` otherwise.
        """
        return all(d.is_delivered() for d in self.drones)

    def _format_move(self, drone: Drone, dest: str) -> str:
        """Format a move into the ``D<id>-<destination>`` output syntax.

        Args:
            drone: The drone performing the move.
            dest: The destination (zone name or connection identifier).

        Returns:
            A string of the form ``"D<drone_id>-<dest>"``.
        """
        return f"D{drone.drone_id}-{dest}"

    def _plan_all_drones(self, start_name: str, end_name: str) -> None:
        """Compute the full schedule of every drone.

        For each drone, computes up to three candidate paths from the start
        hub to the end hub, then greedily builds a schedule for each path
        while respecting zone and connection reservations. The path yielding
        the earliest finish turn is selected, and its reservations are
        committed so subsequent drones take them into account.

        Restricted zones require a two-turn crossing of the connecting
        connection, while other zones are reached in a single turn.

        Args:
            start_name: Name of the start hub.
            end_name: Name of the end hub.

        Raises:
            FlyInError: If no path exists from ``start_name`` to ``end_name``
                for a drone.
        """
        reservations: dict[tuple[str, int], int] = {}

        for drone in self.drones:
            paths = self.pathfinder.find_multiple_paths(start_name,
                                                        end_name,
                                                        k=3)
            if not paths:
                raise FlyInError(
                    f"No valid path found from {start_name} to {end_name}. "
                    f"The graph is disconnected."
                )

            best_path = None
            best_finish_turn = float('inf')
            best_reservations = None
            best_scheduled = None

            for path in paths:
                temp_reservations = dict(reservations)
                temp_scheduled: dict[int, str] = {}
                current_turn = 0
                current_zone = path[0]
                success = True

                for i in range(len(path) - 1):
                    next_zone_name = path[i + 1]
                    next_zone = self.network.get_zone(next_zone_name)

                    if next_zone.zone_type == "restricted":
                        conn = self._find_connection(current_zone,
                                                     next_zone_name)
                        if conn is None:
                            success = False
                            break
                        while True:
                            enter_turn = current_turn + 1
                            arrival_turn = current_turn + 2
                            zone_key = (next_zone_name, arrival_turn)
                            conn_key1 = (
                                f"{conn.zone1_name}-{conn.zone2_name}",
                                enter_turn)
                            conn_key2 = (
                                f"{conn.zone1_name}-{conn.zone2_name}",
                                enter_turn + 1)

                            res_z = temp_reservations.get(zone_key, 0)
                            res_c1 = temp_reservations.get(conn_key1, 0)
                            res_c2 = temp_reservations.get(conn_key2, 0)

                            if next_zone.zone_kind in ("start", "end"):
                                max_z = float('inf')
                            else:
                                max_z = next_zone.max_drones

                            max_c = conn.max_link_capacity

                            if (res_z < max_z
                                    and res_c1 < max_c
                                    and res_c2 < max_c):
                                temp_reservations[zone_key] = res_z + 1
                                temp_reservations[conn_key1] = res_c1 + 1
                                temp_reservations[conn_key2] = res_c2 + 1
                                temp_scheduled[enter_turn] = (
                                    f"{conn.zone1_name}-"
                                    f"{conn.zone2_name}")
                                current_turn = arrival_turn
                                current_zone = next_zone_name
                                break
                            else:
                                current_turn += 1
                                wait_key = (current_zone, current_turn)
                                temp_reservations[wait_key] = (
                                    temp_reservations.get(wait_key, 0) + 1)
                    else:
                        conn = self._find_connection(current_zone,
                                                     next_zone_name)
                        if conn is None:
                            success = False
                            break
                        while True:
                            arrival_turn = current_turn + 1
                            zone_key = (next_zone_name, arrival_turn)
                            conn_key = (f"{conn.zone1_name}-{conn.zone2_name}",
                                        arrival_turn)
                            res_z = temp_reservations.get(zone_key, 0)
                            res_c = temp_reservations.get(conn_key, 0)

                            if next_zone.zone_kind in ("start", "end"):
                                max_z = float('inf')
                            else:
                                max_z = next_zone.max_drones
                            max_c = conn.max_link_capacity

                            if res_z < max_z and res_c < max_c:
                                temp_reservations[zone_key] = res_z + 1
                                temp_reservations[conn_key] = res_c + 1
                                temp_scheduled[arrival_turn] = next_zone_name
                                current_turn = arrival_turn
                                current_zone = next_zone_name
                                break
                            else:
                                current_turn += 1
                                wait_key = (current_zone, current_turn)
                                temp_reservations[wait_key] = (
                                    temp_reservations.get(wait_key, 0) + 1)

                if success and current_turn < best_finish_turn:
                    best_finish_turn = current_turn
                    best_path = path
                    best_reservations = temp_reservations
                    best_scheduled = temp_scheduled

            if best_path and best_reservations and best_scheduled:
                reservations = best_reservations
                drone.path = best_path[1:].copy()
                drone.path_original = best_path[1:].copy()
                self.scheduled_moves[drone.drone_id] = best_scheduled

    def get_metrics(self) -> dict[str, float | int]:
        """Compute aggregate metrics about the simulation.

        Returns:
            A dictionary containing:

            - ``total_turns``: number of turns elapsed.
            - ``drones_delivered``: number of drones successfully delivered.
            - ``drones_total``: total number of drones.
            - ``avg_turns_per_drone``: average arrival turn over the
              delivered drones (``0.0`` if none was delivered).
            - ``total_path_cost``: sum of movement costs of every zone in
              every drone's original path.
            - ``drones_per_turn``: throughput (``drones_total / turns``),
              or ``0.0`` if no turn elapsed.
        """
        delivered = [d for d in self.drones if d.is_delivered()]
        nb = len(self.drones)

        average = 0.0
        if delivered:
            average = sum(d.arrival_turn for d in delivered) / len(delivered)

        total_cost = 0.0
        for drone in self.drones:
            for zone_name in drone.path_original:
                zone = self.network.get_zone(zone_name)
                total_cost += self.pathfinder.get_cost(zone)

        drones_per_turn = 0.0
        if self.turns > 0:
            drones_per_turn = nb / self.turns

        return {
            "total_turns": self.turns,
            "drones_delivered": len(delivered),
            "drones_total": nb,
            "avg_turns_per_drone": average,
            "total_path_cost": total_cost,
            "drones_per_turn": drones_per_turn,
        }
