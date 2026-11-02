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

    def run(self) -> list[str]:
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
