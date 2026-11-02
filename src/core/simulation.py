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

        path = self.pathfinder.find_shortest_path(start_name, end_name)
        if path is None:
            raise RuntimeError(f"No path from {start_name} to {end_name}")

        for i in range(1, self.network.nb_drones + 1):
            drone = Drone(drone_id=i, current_location=start_name)
            drone.path = path[1:]
            self.drones.append(drone)
            start_zone.add_drone(i)

    def run(self) -> list[str]:
        while not self._is_finished() and self.turns < self.max_turns:
            self._execute_turn()
        if not self._is_finished():
            raise RuntimeError(f"Simulation failed after {self.turns} turns")
        return self.output

    def _execute_turn(self) -> str:
        return ""

    def _can_enter_zone(self, zone: Zone) -> bool:
        return not zone.is_full()

    def _can_enter_connection(self, conn: Connection) -> bool:
        return not conn.is_full()

    def _is_finished(self) -> bool:
        return all(d.is_delivered() for d in self.drones)

    def _format_move(self, drone: Drone, dest: str) -> str:
        return f"D{drone.drone_id}-{dest}"
