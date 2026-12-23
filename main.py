"""Command-line entry point for the Fly-in drone routing simulation."""

import argparse
import sys
from pathlib import Path
from network import Network
from parser import Parser
from pathfinder import Pathfinder
from simulation import Simulation
from errors import FlyInError
from terminal_renderer import TerminalRenderer
from pygame_renderer import PygameRenderer


class Application:
    """Command-line application that runs the Fly-in simulation.

    Encapsulates argument parsing, simulation orchestration, and error
    handling in a single object, so that ``main.py`` stays a thin entry
    point and the project remains fully object-oriented.
    """

    RESET = "\033[0m"
    BOLD = "\033[1m"
    CYAN = "\033[36m"
    GREEN = "\033[32m"
    MAGENTA = "\033[35m"

    def __init__(self) -> None:
        """Initialize the application with parsed command-line arguments."""
        self.args = self._parse_args()

    def _parse_args(self) -> argparse.Namespace:
        """Parse command-line arguments.

        Returns:
            The parsed arguments as an :class:`argparse.Namespace`.
        """
        parser = argparse.ArgumentParser(
            description="Fly-in drone routing simulation"
        )
        parser.add_argument(
            "--map",
            type=Path,
            default="maps/easy/01_linear_path.txt",
            help="Path to the map file to simulate"
        )
        parser.add_argument(
            "--terminal",
            action="store_true",
            help="Display terminal output per turn"
        )
        parser.add_argument(
            "--pygame",
            action="store_true",
            help="Display a graphical visualization with Pygame"
        )
        parser.add_argument(
            "--metrics",
            action="store_true",
            help="Display metrics"
        )
        return parser.parse_args()

    def run(self) -> None:
        """Run the full application pipeline."""
        parser = Parser()
        network = parser.parse_file(str(self.args.map))
        pathfinder = Pathfinder(network)
        simulation = Simulation(network, pathfinder)
        output = simulation.run()

        self._display_raw(output)
        if self.args.terminal:
            self._display_terminal(network, output)
        if self.args.metrics:
            self._display_metrics(simulation)
        if self.args.pygame:
            self._display_pygame(network, output)

    def _display_raw(self, output: list[str]) -> None:
        """Print the raw per-turn output."""
        print()
        for line in output:
            print(line)

    def _display_terminal(self, network: Network, output: list[str]) -> None:
        """Print the colorized terminal visualization."""
        print(f"\n{self.BOLD}{self.CYAN}--- Terminal visualisation "
              f"---{self.RESET}:\n")
        terminal = TerminalRenderer(network)
        terminal.display(output)

    def _display_metrics(self, simulation: Simulation) -> None:
        """Print the simulation metrics."""
        metrics = simulation.get_metrics()
        print(f"\n{self.BOLD}{self.CYAN}--- Simulation Metrics "
              f"---{self.RESET}:\n")
        for key, value in metrics.items():
            formatted_key = f"{self.MAGENTA}-{key}{self.RESET}"
            if isinstance(value, float):
                formatted_val = f"{self.GREEN}{value:.2f}{self.RESET}"
            else:
                formatted_val = f"{self.GREEN}{value}{self.RESET}"
            print(f" {formatted_key}: {formatted_val}")
        print()

    def _display_pygame(self, network: Network, output: list[str]) -> None:
        """Open the Pygame visualization."""
        if network.nb_drones > 500:
            print("\nToo many drones for Pygame !")
            print("Please use terminal output to prevent freezing.\n")
        elif network.nb_drones > 100:
            print(f"Warning: {network.nb_drones} "
                  f"drones may be slow in Pygame.")
            game = PygameRenderer(network)
            game.display(output)
        else:
            game = PygameRenderer(network)
            game.display(output)


if __name__ == "__main__":
    try:
        app = Application()
        app.run()
    except FileNotFoundError:
        print("Error: map file not found.", file=sys.stderr)
        sys.exit(1)
    except IsADirectoryError:
        print("Error: map file is a directory.", file=sys.stderr)
        sys.exit(1)
    except PermissionError:
        print("Error: permission denied for this map file.", file=sys.stderr)
        sys.exit(1)
    except UnicodeDecodeError:
        print("Error: map file is not a valid text file.", file=sys.stderr)
        sys.exit(1)
    except FlyInError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("Interrupted by user", file=sys.stderr)
        sys.exit(130)
    except EOFError:
        print("End of input", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"Error: {type(e).__name__} - {e}", file=sys.stderr)
        sys.exit(1)
