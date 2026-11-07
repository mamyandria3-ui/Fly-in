from src.visualizer.base_renderer import BaseRenderer
from src.core.network import Network
from src.models.zone import Zone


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


class TerminalRenderer(BaseRenderer):
    def __init__(self, network: Network) -> None:
        self.network = network

    def display(self, output: list[str]) -> None:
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
        parts = move.split("-", 1)
        drone_id = parts[0]
        dest = parts[1]

        color = self._color_for(dest)
        return f"{BOLD}{drone_id}{RESET}-{color}{dest}{RESET}"

    def _color_for(self, dest: str) -> str:
        if dest not in self.network.zones:
            return CONNECTION_COLOR

        zone = self.network.get_zone(dest)

        if zone.color and zone.color != "none":
            return COLOR_MAP.get(zone.color.lower(), DEFAULT_COLOR)

        return self._fallback_color(zone)

    def _fallback_color(self, zone: Zone) -> str:
        if zone.zone_kind in ("start", "end"):
            return COLOR_MAP["green"]
        if zone.zone_type == "priority":
            return COLOR_MAP["cyan"]
        if zone.zone_type == "restricted":
            return COLOR_MAP["yellow"]
        if zone.zone_type == "blocked":
            return COLOR_MAP["red"]
        return COLOR_MAP["blue"]
