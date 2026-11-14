"""ANSI terminal renderer for the drone routing system.

This module defines the :class:`TerminalRenderer` class, which formats and
prints one line per simulation turn to the terminal, colorizing drone moves
according to the zone color defined on the map (or a type-based fallback
when no color is set). It also exposes the ANSI escape-code tables used for
coloring.
"""

from network import Network
from zone import Zone


RESET = "\033[0m"
BOLD = "\033[1m"
YELLOW = "\033[33m"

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
        rendered with a ``(no movement)`` hint in yellow.

        Args:
            output: The list of per-turn strings produced by the simulation.
                Each string may be empty or contain several space-separated
                moves.
        """
        for turn, line in enumerate(output, start=1):
            if not line:
                print(f"{BOLD}Turn {turn}:{RESET} {YELLOW} "
                      f"(no movement){RESET}")
            else:
                colorized = " ".join(
                    self._colorize_move(m) for m in line.split()
                )
                print(f"{BOLD}Turn {turn}:{RESET} {colorized}")
            
    def _colorize_move(self, move: str) -> str:
        """Apply colorization to a single ``D<id>-<dest>`` move.

        The drone identifier is bold, and the destination is colored based on
        :meth:`_color_for`.

        Args:
            move: A move string of the form ``"D<drone_id>-<dest>"``.

        Returns:
            The move string wrapped with the appropriate ANSI escape codes.
        """
        parts = move.split("-", 1)
        drone_id = parts[0]
        dest = parts[1]

        color = self._color_for(dest)
        return f"{BOLD}{drone_id}{RESET}-{color}{dest}{RESET}"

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
            return CONNECTION_COLOR

        zone = self.network.get_zone(dest)

        if zone.color and zone.color != "none":
            return COLOR_MAP.get(zone.color.lower(), DEFAULT_COLOR)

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
            return COLOR_MAP["green"]
        if zone.zone_type == "priority":
            return COLOR_MAP["cyan"]
        if zone.zone_type == "restricted":
            return COLOR_MAP["yellow"]
        if zone.zone_type == "blocked":
            return COLOR_MAP["red"]
        return COLOR_MAP["blue"]