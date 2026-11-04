from src.core.network import Network
from src.core.pathfinder import Pathfinder
from src.models.drone import Drone
from src.models.zone import Zone
from src.models.connection import Connection


class Simulation:
    def __init__(self, network: Network, pathfinder: Pathfinder) -> None:
        self.network = network
        self.pathfinder = pathfinder
        self.turns: int = 0
        self.output: list[str] = []
        self.max_turns: int = 500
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

        print(f" total paths: {len(paths)}, usable: {len(usable_paths)}")
        for i, p in enumerate(usable_paths):
            print(f" usable[{i}]: cost={path_cost(p):.2f} -> {p}")

        for i in range(1, self.network.nb_drones + 1):
            drone = Drone(drone_id=i, current_location=start_name)
            chosen = usable_paths[(i - 1) % len(usable_paths)]
            drone.path = chosen[1:]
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
                    drone.mark_delivered()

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

            if next_zone.zone_type == "restricted":
                conn = self._find_connection(drone.current_location, next_dest_name)

                if conn is None:
                    continue
                if self._can_enter_connection(conn):
                    source_zone = self.network.get_zone(drone.current_location)
                    source_zone.remove_drone(drone.drone_id)
                    conn.add_drone(drone.drone_id)
                    drone.start_transit(conn, turns=2)
                    line_parts.append(self._format_move(
                        drone, f"{conn.zone1_name}-{conn.zone2_name}"
                    ))

            else:
                if self._can_enter_zone(next_zone):
                    source_zone = self.network.get_zone(drone.current_location)
                    source_zone.remove_drone(drone.drone_id)
                    next_zone.add_drone(drone.drone_id)
                    drone.move_to_zone(next_dest_name)
                    drone.advance_path()
                    if next_dest_name == self.network.end_hub_name:
                        drone.mark_delivered()
                    line_parts.append(self._format_move(drone, next_dest_name))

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
