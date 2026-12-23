"""ANSI terminal renderer for the drone routing system.

This module defines the :class:`TerminalRenderer` class, which formats and
prints one line per simulation turn to the terminal, colorizing drone moves
according to the zone color defined on the map (or a type-based fallback
when no color is set). It also exposes the ANSI escape-code tables used for
coloring.
"""

import textwrap

from network import Network
from zone import Zone


class TerminalRenderer:
    """Render simulation output to the terminal with ANSI colors.

    The renderer prints one line per turn, coloring each move based on the
    destination's zone color if defined, or a fallback color depending on the
    zone kind and type. Moves through connections are rendered with a
    dedicated color.

    Attributes:
        network: The :class:`Network` used to look up zone metadata when
            choosing colors.
    """

    RESET = "\033[0m"
    BOLD = "\033[1m"
    YELLOW = "\033[33m"
    RED = "\033[31m"
    GREEN = "\033[32m"

    COLOR_MAP: dict[str, str] = {
        "black": "\033[30m",
        "red": "\033[31m",
        "green": "\033[32m",
        "yellow": "\033[33m",
        "blue": "\033[34m",
        "magenta": "\033[35m",
        "cyan": "\033[36m",
        "white": "\033[37m",
        "gray": "\033[90m",
        "grey": "\033[90m",
        "orange": "\033[38;5;208m",
        "purple": "\033[38;5;93m",
        "brown": "\033[38;5;94m",
        "maroon": "\033[38;5;52m",
        "darkred": "\033[38;5;88m",
        "lime": "\033[38;5;118m",
        "violet": "\033[38;5;177m",
        "crimson": "\033[38;5;161m",
        "gold": "\033[38;5;220m",
    }

    DEFAULT_COLOR = "\033[37m"
    CONNECTION_COLOR = "\033[35m"

    RAINBOW_PALETTE = [
        "\033[31m",
        "\033[33m",
        "\033[32m",
        "\033[36m",
        "\033[34m",
        "\033[35m",
    ]

    def __init__(self, network: Network) -> None:
        """Initialize the renderer with the given network.

        Args:
            network: The :class:`Network` whose zones are used for color
                lookup.
        """
        self.network = network

    def display(self, output: list[str]) -> None:
        """Print the full simulation output to the terminal.

        Each element of ``output`` is printed on its own line, prefixed with
        a bold turn header. Moves are colorized, and empty turn lines are
        rendered with a ``(no movement)`` hint in yellow. After each turn,
        the current occupancy of every zone is printed.

        Args:
            output: The list of per-turn strings produced by the simulation.
                Each string may be empty or contain several space-separated
                moves.
        """
        zones_states = self._replay_zone_states(output)
        for turn, line in enumerate(output, start=1):
            if not line:
                print(f"{self.BOLD}Turn {turn}:{self.RESET} {self.YELLOW} "
                      f"(no movement){self.RESET}")
            else:
                colorized = " ".join(
                    self._colorize_move(m) for m in line.split()
                )
                print(f"{self.RED}Turn {turn}:{self.RESET} {colorized}")
            print()
            self._print_zone_states(zones_states[turn - 1])
            print()

    def _colorize_move(self, move: str) -> str:
        """Apply colorization to a single ``D<id>-<dest>`` move.

        The drone identifier is bold, and the destination is colored based on
        :meth:`_color_for`. A destination whose zone declares
        ``color=rainbow`` is rendered with a cycling rainbow effect.

        Args:
            move: A move string of the form ``"D<drone_id>-<dest>"``.

        Returns:
            The move string wrapped with the appropriate ANSI escape codes.
        """
        parts = move.split("-", 1)
        drone_id = parts[0]
        dest = parts[1]

        if dest in self.network.zones:
            zone = self.network.get_zone(dest)
            if zone.color == "rainbow":
                return (
                    f"{self.BOLD}{drone_id}{self.RESET}-"
                    f"{self._rainbow_text(dest)}"
                )

        color = self._color_for(dest)
        return f"{self.BOLD}{drone_id}{self.RESET}-{color}{dest}{self.RESET}"

    def _rainbow_text(self, text: str) -> str:
        """Render text with a cycling rainbow color per character.

        Each character is wrapped in a different ANSI color, cycling through
        six saturated hues.

        Args:
            text: The text to render in rainbow colors.

        Returns:
            The input text with ANSI color codes between characters, ending
            with a reset code.
        """
        return "".join(
            self.RAINBOW_PALETTE[i % len(self.RAINBOW_PALETTE)] + char
            for i, char in enumerate(text)
        ) + self.RESET

    def _color_for(self, dest: str) -> str:
        """Return the ANSI color code to use for a given destination.

        If the destination is not a known zone, it is assumed to be a
        connection and rendered with :data:`CONNECTION_COLOR`. Otherwise, the
        zone's explicit color is used when defined, falling back to
        :meth:`_fallback_color` for type-based coloring.

        Args:
            dest: The destination string (a zone name or a connection
                identifier).

        Returns:
            The ANSI escape sequence corresponding to the chosen color.
        """
        if dest not in self.network.zones:
            return self.CONNECTION_COLOR

        zone = self.network.get_zone(dest)

        if zone.color and zone.color != "none":
            return self.COLOR_MAP.get(zone.color.lower(), self.DEFAULT_COLOR)

        return self._fallback_color(zone)

    def _fallback_color(self, zone: Zone) -> str:
        """Return a default color for a zone that has no explicit color.

        The fallback color depends on the zone kind and type:

        - ``"start"`` and ``"end"`` kinds: green
        - ``"priority"`` type: cyan
        - ``"restricted"`` type: yellow
        - ``"blocked"`` type: red
        - any other zone: blue

        Args:
            zone: The :class:`Zone` whose fallback color is requested.

        Returns:
            The ANSI escape sequence corresponding to the chosen color.
        """
        if zone.zone_kind in ("start", "end"):
            return self.COLOR_MAP["green"]
        if zone.zone_type == "priority":
            return self.COLOR_MAP["cyan"]
        if zone.zone_type == "restricted":
            return self.COLOR_MAP["yellow"]
        if zone.zone_type == "blocked":
            return self.COLOR_MAP["red"]
        return self.COLOR_MAP["blue"]

    def _replay_zone_states(self,
                            output: list[str]) -> list[dict[str, int]]:
        """Reconstruct zone occupancy at the end of each turn.

        Starts from the initial state (all drones in the start hub) and
        applies the moves of each turn. Returns a list where element ``i``
        is the zone occupancy after turn ``i + 1``.

        A drone in transit on a connection does **not** count as being in any
        zone. Only drones whose current location is a zone name are counted.

        Args:
            output: The list of per-turn strings produced by the simulation.

        Returns:
            A list of dicts mapping zone names to the number of drones
            inside them after each turn.
        """
        drone_pos: dict[int, str] = {
            i: self.network.start_hub_name
            for i in range(1, self.network.nb_drones + 1)
        }

        states: list[dict[str, int]] = []
        for line in output:
            if line:
                for move in line.split():
                    parts = move.split("-", 1)
                    drone_id = int(parts[0][1:])
                    dest = parts[1]
                    drone_pos[drone_id] = dest

            counts: dict[str, int] = {
                name: 0 for name in self.network.zones
            }
            for pos in drone_pos.values():
                if pos in self.network.zones:
                    counts[pos] += 1
            states.append(counts)

        return states

    def _print_zone_states(self, counts: dict[str, int]) -> None:
        """Print the occupancy of every zone, wrapped for readability.

        Zones are printed as ``ZoneName(count)``, sorted alphabetically.
        The output wraps at 100 characters, with continuation lines
        indented to align with the first zone name. Zone names are
        **not colored** to keep the line readable when many zones are
        present.

        Args:
            counts: Mapping from zone name to the number of drones inside
                it at the current turn.
        """
        parts: list[str] = []
        for zone_name in self.network.zones:
            zone = self.network.get_zone(zone_name)
            count = counts.get(zone_name, 0)
            total = str(zone.max_drones)
            if zone.zone_kind in ("start", "end"):
                parts.append(
                    f"{zone_name}{self.YELLOW}"
                    f"({count}/inf)"
                    f"{self.RESET}"
                )
            else:
                parts.append(
                    f"{zone_name}{self.YELLOW}"
                    f"({count}/{total})"
                    f"{self.RESET}"
                )
        text = f"{self.GREEN}Zones:{self.RESET} " + " ".join(parts)
        for line in textwrap.wrap(text,
                                  width=100,
                                  subsequent_indent="       "):
            print(f"  {line}")
