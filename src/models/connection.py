from pydantic import BaseModel, Field


class Connection(BaseModel):
    zone1_name: str
    zone2_name: str
    max_link_capacity: int = 1
    drones_in_transit: set[int] = Field(default_factory=set)

    def is_full(self) -> bool:
        if len(self.drones_in_transit) >= self.max_link_capacity:
            return True
        return False

    def add_drone(self, drone_id: int) -> None:
        if self.is_full():
            raise ValueError(
                    f"Connection {self.zone1_name}- "
                    f"{self.zone2_name} is full"
            )
        self.drones_in_transit.add(drone_id)

    def remove_drone(self, drone_id: int) -> None:
        self.drones_in_transit.discard(drone_id)

    def get_other_zone(self, current_zone: str) -> str:
        if current_zone == self.zone1_name:
            return self.zone2_name
        if current_zone == self.zone2_name:
            return self.zone1_name
        raise ValueError(
                f"Current zone {current_zone} not in connection "
                f"{self.zone1_name}-{self.zone2_name}"
        )

    def connects(self, zone_name: str) -> bool:
        return zone_name in (self.zone1_name, self.zone2_name)
