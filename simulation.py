from network import Network
from pathfinder import Pathfinder
from drone import Drone
from zone import Zone
from connection import Connection
from errors import FlyInError


class Simulation:
    def __init__(self, network: Network, pathfinder: Pathfinder) -> None:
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
        line_parts: list[str] = []
        self.turns += 1


        for drone in self.drones:
            if drone.is_delivered() or drone.is_in_transit():
                continue

            action = self.scheduled_moves[drone.drone_id].get(self.turns)
            if action:
                source_zone = self.network.get_zone(str(drone.current_location))
                source_zone.remove_drone(drone.drone_id)

                if "-" in action and action not in self.network.zones:
                    conn = self._find_connection(str(drone.current_location), drone.path[0])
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
        return not zone.is_full()

    def _find_connection(self, zone1: str, zone2: str) -> Connection | None:
        for conn in self.network.get_connections_from(zone1):
            if conn.get_other_zone(zone1) == zone2:
                return conn
        return None

    def _can_enter_connection(self, conn: Connection) -> bool:
        return not conn.is_full()

    def _is_finished(self) -> bool:
        return all(d.is_delivered() for d in self.drones)

    def _format_move(self, drone: Drone, dest: str) -> str:
        return f"D{drone.drone_id}-{dest}"

    def _plan_all_drones(self, start_name: str, end_name: str) -> None:
        reservations: dict[tuple[str, int], int] = {}

        for drone in self.drones:
            paths = self.pathfinder.find_multiple_paths(start_name, end_name, k=3)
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
                        conn = self._find_connection(current_zone, next_zone_name)
                        if conn is None:
                            success = False
                            break
                        while True:
                            enter_turn = current_turn + 1
                            arrival_turn = current_turn + 2
                            zone_key = (next_zone_name, arrival_turn)
                            conn_key1 = (f"{conn.zone1_name}-{conn.zone2_name}", enter_turn)
                            conn_key2 = (f"{conn.zone1_name}-{conn.zone2_name}", enter_turn + 1)

                            res_z = temp_reservations.get(zone_key, 0)
                            res_c1 = temp_reservations.get(conn_key1, 0)
                            res_c2 = temp_reservations.get(conn_key2, 0)

                            max_z = float('inf') if next_zone.zone_kind in ("start", "end") else next_zone.max_drones
                            max_c = conn.max_link_capacity

                            if res_z < max_z and res_c1 < max_c and res_c2 < max_c:
                                temp_reservations[zone_key] = res_z + 1
                                temp_reservations[conn_key1] = res_c1 + 1
                                temp_reservations[conn_key2] = res_c2 + 1
                                temp_scheduled[enter_turn] = f"{conn.zone1_name}-{conn.zone2_name}"
                                current_turn = arrival_turn
                                current_zone = next_zone_name
                                break
                            else:
                                current_turn += 1
                                wait_key = (current_zone, current_turn)
                                temp_reservations[wait_key] = temp_reservations.get(wait_key, 0) + 1
                    else:
                        conn = self._find_connection(current_zone, next_zone_name)
                        if conn is None:
                            success = False
                            break
                        while True:
                            arrival_turn = current_turn + 1
                            zone_key = (next_zone_name, arrival_turn)
                            conn_key = (f"{conn.zone1_name}-{conn.zone2_name}", arrival_turn)
                            res_z = temp_reservations.get(zone_key, 0)
                            res_c = temp_reservations.get(conn_key, 0)
                            max_z = float('inf') if next_zone.zone_kind in ("start", "end") else next_zone.max_drones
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
                                temp_reservations[wait_key] = temp_reservations.get(wait_key, 0) + 1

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
