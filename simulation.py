from network import Network
from pathfinder import Pathfinder
from drone import Drone
from zone import Zone
from connection import Connection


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

        paths = self.pathfinder.find_multiple_paths(start_name, end_name, k=3)
        if not paths:
            raise RuntimeError(f"No path from {start_name} to {end_name}")

        def path_cost(p: list[str]) -> float:
            cost = 0.0
            for z in p[1:]:
                cost += self.pathfinder.get_cost(self.network.get_zone(z))
            return cost

        best_cost = path_cost(paths[0])
        limit = best_cost * 1.2

        usable_paths = [p for p in paths if path_cost(p) <= limit]

        for i in range(1, self.network.nb_drones + 1):
            drone = Drone(drone_id=i, current_location=start_name)
            chosen = usable_paths[(i - 1) % len(usable_paths)]
            drone.path = chosen[1:]
            drone.path_original = chosen[1:].copy()
            self.drones.append(drone)
            start_zone.add_drone(i)

    def run(self) -> list[str]:
        while not self._is_finished() and self.turns < self.max_turns:
            line = self._execute_turn()
            self.output.append(line)
        if not self._is_finished():
            raise RuntimeError(f"Simulation failed after {self.turns} turns")
        return self.output

    def _execute_turn(self) -> str:
        line_parts: list[str] = []

        for drone in self.drones:
            if drone.is_delivered() or not drone.is_in_transit():
                continue
            if not drone.path:
                continue
            if not isinstance(drone.current_location, Connection):
                continue

            connection = drone.current_location
            arrived = drone.update_transit()

            if arrived:
                dest_name = drone.path[0]
                dest_zone = self.network.get_zone(dest_name)

                connection.remove_drone(drone.drone_id)
                dest_zone.add_drone(drone.drone_id)
                drone.move_to_zone(dest_name)
                drone.advance_path()

                if dest_name == self.network.end_hub_name:
                    drone.mark_delivered(self.turns + 1)

                line_parts.append(self._format_move(drone, dest_name))

        for drone in self.drones:
            if drone.is_delivered() or drone.is_in_transit():
                continue
            if not drone.path:
                continue
            if not isinstance(drone.current_location, str):
                continue

            next_dest_name = drone.path[0]
            next_zone = self.network.get_zone(next_dest_name)

            conn = self._find_connection(drone.current_location,
                                         next_dest_name)
            if conn is None:
                continue

            if next_zone.zone_type == "restricted":
                if self._can_enter_connection(conn):
                    source_zone = self.network.get_zone(drone.current_location)
                    source_zone.remove_drone(drone.drone_id)
                    conn.add_drone(drone.drone_id)
                    drone.start_transit(conn, turns=2)
                    line_parts.append(self._format_move(
                        drone, f"{conn.zone1_name}-{conn.zone2_name}"
                    ))

            else:
                if self._can_enter_zone(next_zone) and self._can_enter_connection(conn):
                    source_zone = self.network.get_zone(drone.current_location)
                    source_zone.remove_drone(drone.drone_id)
                    next_zone.add_drone(drone.drone_id)
                    conn.add_drone(drone.drone_id)
                    drone.move_to_zone(next_dest_name)
                    drone.advance_path()
                    if next_dest_name == self.network.end_hub_name:
                        drone.mark_delivered(self.turns + 1)
                    line_parts.append(self._format_move(drone, next_dest_name))

        for conn in self.network.connections:
            for drone_id in list(conn.drones_in_transit):
                drone = next(d for d in self.drones if d.drone_id == drone_id)
                if not drone.is_in_transit():
                    conn.remove_drone(drone_id)

        self.turns += 1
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
