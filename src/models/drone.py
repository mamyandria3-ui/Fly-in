from pydantic import BaseModel, Field
from .connection import Connection


class Drone(BaseModel):
    drone_id: int
    current_location: str | Connection
    path: list[str] = Field(default_factory=list)
    status: str = "waiting"
    turns_in_transit: int = 0
    arrival_turn: int = -1
    path_original: list[str] = Field(default_factory=list)

    def is_delivered(self) -> bool:
        return self.status == "delivered"

    def is_in_transit(self) -> bool:
        return self.status == "in_transit"

    def get_next_destination(self) -> str | None:
        if not self.path:
            return None
        return self.path[0]

    def advance_path(self) -> None:
        if self.path:
            self.path.pop(0)

    def move_to_zone(self, zone_name: str) -> None:
        self.current_location = zone_name
        self.status = "waiting"
        self.turns_in_transit = 0

    def start_transit(self, connection: Connection, turns: int) -> None:
        self.current_location = connection
        self.status = "in_transit"
        self.turns_in_transit = turns

    def update_transit(self) -> bool:
        if self.turns_in_transit > 0:
            self.turns_in_transit -= 1
        return self.turns_in_transit == 0

    def mark_delivered(self, turn: int) -> None:
        self.status = "delivered"
        self.arrival_turn = turn
        
