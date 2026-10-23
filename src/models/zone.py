from pydantic import BaseModel, Field


class Zone(BaseModel):
    name: str
    x: int
    y: int
    zone_type: str = "normal"
    color: str = "none"
    max_drones: int = 1
    zone_kind: str = "regular"
    current_drones: set[int] = Field(default_factory=set)

    def is_full(self) -> bool:
        if self.zone_kind in ("start", "end"):
            return False
        if len(self.current_drones) >= self.max_drones:
            return True
        return False

    def add_drone(self, drone_id: int) -> None:
        if self.is_full():
            raise ValueError(f"Zone '{self.name}' is full")
        self.current_drones.add(drone_id)

    def remove_drone(self, drone_id: int) -> None:
        self.current_drones.discard(drone_id)

    def get_movement_cost(self) -> int | float:
        if self.zone_type in ("normal", "priority"):
            return 1
        elif self.zone_type == "restricted":
            return 2
        elif self.zone_type == "blocked":
            return float('inf')
        raise ValueError(f"Unknown Zone type: {self.zone_type}.")

    def is_accessible(self) -> bool:
        return self.zone_type != "blocked"
