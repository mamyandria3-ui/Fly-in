"""Input file parser for the drone routing system.

This module defines the :class:`Parser` class, which reads a map description
file and builds the corresponding :class:`Network`. The parser validates the
syntax and semantics of each line (number of drones, zones/hubs, connections,
and metadata) and raises :class:`ParseError` or :class:`FlyInError` on
invalid input.
"""

from errors import FlyInError, ParseError
from network import Network
from connection import Connection
from zone import Zone


class Parser:
    """Parse a map description file into a :class:`Network`.

    The parser reads the input file line by line, ignoring comments (starting
    with ``#``) and blank lines, and dispatches each meaningful line to the
    appropriate handler. It enforces that the first meaningful line defines
    the number of drones, that zones are unique, that connections reference
    existing zones, and that both a start and an end hub are defined.

    Attributes:
        network: The :class:`Network` instance being built during parsing.
        seen_connections: Set of already seen connections, normalized as
            sorted ``(zone1, zone2)`` tuples, used to detect duplicates.
        nb_drones_set: Whether the ``nb_drones`` directive has already been
            parsed.
    """

    def __init__(self) -> None:
        """Initialize the parser with an empty network and clean state."""
        self.network: Network = Network()
        self.seen_connections: set[tuple[str, str]] = set()
        self.nb_drones_set: bool = False
        self.seen_coords: dict[tuple[int, int], str] = {}

    def parse_file(self, filepath: str) -> Network:
        """Parse the given map description file.

        Reads the file, strips comments and blank lines, and parses each
        meaningful line. The first meaningful line must be an ``nb_drones:``
        directive. After parsing, the method checks that a start hub and an
        end hub have been defined.

        Args:
            filepath: Path to the map description file.

        Returns:
            The fully built :class:`Network`.

        Raises:
            ParseError: If a line is malformed or semantically invalid, or if
                the first meaningful line is not ``nb_drones:``.
            FlyInError: If no start hub or no end hub is defined.
            OSError: If the file cannot be opened or read.
        """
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
        """Dispatch a single meaningful line to the appropriate handler.

        Args:
            line: The stripped line to parse (without comment or surrounding
                whitespace).
            line_num: Line number in the input file, used for error messages.

        Raises:
            ParseError: If the line does not start with a known directive.
        """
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
        """Parse an ``nb_drones:`` directive.

        Sets the network's ``nb_drones`` value. The value must be a strictly
        positive integer, must not exceed an upper bound, and must appear
        only once.

        Args:
            line: The line containing the ``nb_drones`` directive.
            line_num: Line number in the input file, used for error messages.

        Raises:
            ParseError: If the directive is duplicated, if the value is not
                an integer, if it is not positive, or if it exceeds the
                maximum allowed value.
        """
        if self.nb_drones_set:
            raise ParseError(line_num, "Duplicate nb_drones definition")

        nb = line.split(":", 1)[1].strip()
        try:
            nb_int = int(nb)
        except ValueError:
            raise ParseError(line_num,
                             f"Invalid nb_drones: {nb} is not an integer")

        if nb_int <= 0:
            raise ParseError(line_num,
                             f"nb_drones must be positive, got {nb_int}.")

        self.network.nb_drones = nb_int
        self.nb_drones_set = True

    def _parse_zone(self, line: str, line_num: int, kind: str) -> None:
        """Parse a ``hub:``, ``start_hub:`` or ``end_hub:`` directive.

        Builds a :class:`Zone` from the line's content and metadata, checks
        its validity (coordinates, type, capacity), and registers it in the
        network. Start and end hubs have a forced capacity of ``1`` and are
        recorded on the network as ``start_hub_name`` / ``end_hub_name``.

        Args:
            line: The line containing the zone directive.
            line_num: Line number in the input file, used for error messages.
            kind: Zone kind, one of ``"start"``, ``"end"`` or ``"regular"``.

        Raises:
            ParseError: If the zone format, coordinates, type, capacity, or
                name are invalid, or if a start/end hub is defined twice.
        """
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

        if '-' in name:
            raise ParseError(line_num,
                             f"Invalid zone {name}: dashes are forbidden")

        try:
            x = int(x_str)
            y = int(y_str)
        except ValueError:
            raise ParseError(line_num, f"Invalid coordinates {x_str} {y_str}")

        if (x, y) in self.seen_coords:
            other = self.seen_coords[(x, y)]
            raise ParseError(line_num,
                             f"Coordinates {x, y} already used by {other}")

        data = self._parse_metadata(meta, line_num)
        self._validate_metadata_key(data,
                                    {"zone", "color", "max_drones"},
                                    line_num,
                                    "zone")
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
        self.seen_coords[(x, y)] = name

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
        """Parse a ``connection:`` directive.

        Validates the connection format (``zone1-zone2``), checks that both
        zones exist, ensures the connection is not a duplicate, and builds a
        :class:`Connection` with the given capacity, then registers it in the
        network.

        Args:
            line: The line containing the ``connection`` directive.
            line_num: Line number in the input file, used for error messages.

        Raises:
            ParseError: If the connection format, capacity, or duplicate
                check fails.
            FlyInError: If either of the referenced zones does not exist.
        """
        connection = line.split(":", 1)[1]
        if "[" in connection:
            parts = connection.split("[", 1)
            core = parts[0].strip()
            meta = "[" + parts[1]
        else:
            core = connection.strip()
            meta = ""

        parts_connection = [p.strip() for p in core.split("-")]
        if len(parts_connection) != 2:
            raise ParseError(line_num, f"Invalid connection format: {core}")
        zone1, zone2 = parts_connection

        if zone1 not in self.network.zones:
            raise ParseError(line_num, f"Zone {zone1} not found")
        if zone2 not in self.network.zones:
            raise ParseError(line_num, f"Zone {zone2} not found")

        pair = (min(zone1, zone2), max(zone1, zone2))
        if pair in self.seen_connections:
            raise ParseError(line_num, f"Duplicate connection {pair}")
        self.seen_connections.add(pair)

        data = self._parse_metadata(meta, line_num)
        self._validate_metadata_key(data,
                                    {"max_link_capacity"},
                                    line_num,
                                    "connection")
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

    def _validate_metadata_key(self,
                               data: dict[str, str],
                               allowed: set[str],
                               line_num: int,
                               context: str) -> None:
        """Validate that every metadata key is allowed in the given context.

        Args:
            data: Metadata dictionary parsed from the line.
            allowed: set of valid keys for this context.
            line_num: line number in the input file
            context: human-readable context ("zone" or "connection"),

        Raises:
            ParseError: if a key is not in 'allowed',
        """
        for key in data:
            if key not in allowed:
                raise ParseError(line_num,
                                 f"Unknown {context} metadata key '{key}'")

    def _parse_metadata(self,
                        metadata_str: str, line_num: int) -> dict[str, str]:
        """Parse a metadata block of the form ``[key=value key=value ...]``.

        Args:
            metadata_str: The metadata string, including the surrounding
                square brackets. May be empty.
            line_num: Line number in the input file, used for error messages.

        Returns:
            A dictionary mapping each metadata key to its raw string value.
            Returns an empty dictionary if ``metadata_str`` is empty.

        Raises:
            ParseError: If the metadata block is malformed (missing brackets
                or a token without ``=``).
        """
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
            if key in result:
                raise ParseError(line_num, f"Duplicate metadata: {key}")
            result[key] = value
        return result
