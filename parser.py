from errors import FlyInError, ParseError
from network import Network
from connection import Connection
from zone import Zone


class Parser:
    def __init__(self) -> None:
        self.network: Network = Network()
        self.seen_connections: set[tuple[str, str]] = set()
        self.nb_drones_set: bool = False

    def parse_file(self, filepath: str) -> Network:
        with open(filepath, 'r', encoding="utf-8") as file:
            first_content_line = True
            for line_num, line in enumerate(file, start=1):
                comment_pos = line.find("#")
                if comment_pos != -1:
                    line = line[:comment_pos]
                stripped = line.strip()
                if not stripped:
                    continue
                if first_content_line:
                    first_content_line = False
                    if not stripped.startswith("nb_drones:"):
                        raise ParseError(
                            line_num,
                            "First non-comment line must be nb_drones")
                self._parse_line(stripped, line_num)
        if not self.network.start_hub_name:
            raise FlyInError("Missing start_hub: no start zone defined.")
        if not self.network.end_hub_name:
            raise FlyInError("Missing end_hub: no end zone defined.")

        return self.network

    def _parse_line(self, line: str, line_num: int) -> None:
        if line.startswith("nb_drones:"):
            self._parse_nb_drones(line, line_num)
        elif line.startswith("connection:"):
            self._parse_connection(line, line_num)
        elif line.startswith("start_hub:"):
            self._parse_zone(line, line_num, "start")
        elif line.startswith("end_hub:"):
            self._parse_zone(line, line_num, "end")
        elif line.startswith("hub:"):
            self._parse_zone(line, line_num, "regular")
        else:
            raise ParseError(line_num, f"Unknown line format: '{line}'")

    def _parse_nb_drones(self, line: str, line_num: int) -> None:
        if self.nb_drones_set:
            raise ParseError(line_num, "Duplicate nb_drones definition")

        nb = line.split(":")[1].strip()
        try:
            nb_int = int(nb)
        except ValueError:
            raise ParseError(line_num,
                             f"Invalid nb_drones: {nb} is not an integer")

        if nb_int <= 0:
            raise ParseError(line_num,
                             f"nb_drones must be positive, got {nb_int}.")

        if nb_int > 5000:
            raise ParseError(line_num,
                             f"nb_drones is unreasonably high {nb_int}, "
                             f"maximum allowed is 100 000 to prevent memory crashes."
            )

        self.network.nb_drones = nb_int
        self.nb_drones_set = True

    def _parse_zone(self, line: str, line_num: int, kind: str) -> None:
        body = line.split(":", 1)[1].strip()

        if "[" in body:
            parts = body.split("[", 1)
            core = parts[0].strip()
            meta = "[" + parts[1]
        else:
            core = body
            meta = ""

        tokens = core.split()
        if len(tokens) != 3:
            raise ParseError(line_num, f"Invalid zone format: '{core}'")
        name, x_str, y_str = tokens

        try:
            x = int(x_str)
            y = int(y_str)
        except ValueError:
            raise ParseError(line_num, f"Invalid coordinates {x_str} {y_str}")

        data = self._parse_metadata(meta, line_num)
        zone_type = data.get("zone", "normal")
        color = data.get("color", "none")
        max_drones_str = data.get("max_drones", "1")

        valid_zone = ("normal", "blocked", "restricted", "priority")
        if zone_type not in valid_zone:
            raise ParseError(line_num, f"Invalid zone: {zone_type}")

        if kind in ("start", "end"):
            max_drones = 1
        else:
            try:
                max_drones = int(max_drones_str)
            except ValueError:
                raise ParseError(line_num,
                                 f"Invalid max_drones: {max_drones_str} "
                                 f"is not an integer.")

            if max_drones <= 0:
                raise ParseError(line_num,
                                 f"max_drones must be positive, "
                                 f"got {max_drones}.")

        if name in self.network.zones:
            raise ParseError(line_num, f"Zone {name} already exists.")

        zone = Zone(
            name=name,
            x=x,
            y=y,
            zone_type=zone_type,
            color=color,
            max_drones=max_drones,
            zone_kind=kind,
        )
        self.network.add_zone(zone)

        if kind == "start":
            if self.network.start_hub_name:
                raise ParseError(line_num,
                                 f"Duplicate start_hub: "
                                 f"{self.network.start_hub_name} "
                                 f"already set")
            self.network.start_hub_name = name
        elif kind == "end":
            if self.network.end_hub_name:
                raise ParseError(line_num,
                                 f"Duplicate end_hub: "
                                 f"{self.network.end_hub_name} "
                                 f"already set")
            self.network.end_hub_name = name

    def _parse_connection(self, line: str, line_num: int) -> None:
        connection = line.split(":")[1]
        if "[" in connection:
            parts = connection.split("[", 1)
            core = parts[0].strip()
            meta = "[" + parts[1]
        else:
            core = connection.strip()
            meta = ""

        parts_connection = core.split("-")
        if len(parts_connection) != 2:
            raise ParseError(line_num, f"Invalid connection format: {core}")
        zone1, zone2 = parts_connection

        if zone1 not in self.network.zones:
            raise FlyInError(f"Zone '{zone1}' not found (line {line_num})")
        if zone2 not in self.network.zones:
            raise FlyInError(f"Zone '{zone2}' not found (line {line_num})")

        pair = (min(zone1, zone2), max(zone1, zone2))
        if pair in self.seen_connections:
            raise ParseError(line_num, f"Duplicate connection {pair}")
        self.seen_connections.add(pair)

        data = self._parse_metadata(meta, line_num)
        raw_capacity = data.get("max_link_capacity", "1")

        try:
            capacity = int(raw_capacity)
        except ValueError:
            raise ParseError(line_num,
                             f"Invalid max_link_capacity: {raw_capacity} "
                             f"is not an integer.")

        if capacity <= 0:
            raise ParseError(line_num,
                             f"max_link_capacity must be positive, "
                             f"got {capacity}.")

        new_connect = Connection(
            zone1_name=zone1,
            zone2_name=zone2,
            max_link_capacity=capacity,
        )

        self.network.add_connection(new_connect)

    def _parse_metadata(self,
                        metadata_str: str, line_num: int) -> dict[str, str]:
        if not metadata_str:
            return {}
        
        if not metadata_str.startswith("[") or not metadata_str.endswith("]"):
            raise ParseError(line_num, f"Malformed metadata: {metadata_str}") 

        metadata = metadata_str.strip('[]').split()
        result = {}
        for token in metadata:
            if not token:
                continue
            if '=' not in token:
                raise ParseError(line_num, f"Invalid metadata: {token}")
            key, value = token.split('=', 1)
            result[key] = value
        return result
