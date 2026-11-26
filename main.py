"""Command-line entry point for the Fly-in drone routing simulation.

This module provides the ``main`` entry point of the project. It parses the
command-line arguments, reads and parses the map file, runs the simulation,
and prints the resulting moves. Optional flags enable a terminal
visualisation, simulation metrics, and a Pygame-based graphical animation.
It also translates common runtime errors into clean, user-friendly messages
with appropriate exit codes.
"""

import argparse
import sys
from pathlib import Path
from parser import Parser
from pathfinder import Pathfinder
from simulation import Simulation
from errors import FlyInError
from terminal_renderer import TerminalRenderer
from pygame_renderer import PygameRenderer


RESET = "\033[0m"
BOLD = "\033[1m"
CYAN = "\033[36m"
GREEN = "\033[32m"
MAGENTA = "\033[35m"


def parse_args() -> argparse.Namespace:
    """Parse command-line arguments.

    Defines and parses the arguments supported by the program:

    - ``--map``: path to the map file to simulate (defaults to
      ``maps/easy/01_linear_path.txt``).
    - ``--terminal``: enable the per-turn terminal visualisation.
    - ``--pygame``: enable the Pygame graphical visualisation.
    - ``--metrics``: print simulation metrics at the end.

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


def main(args: argparse.Namespace) -> None:
    """Run the simulation and optionally display visualisations and metrics.

    Parses the map file, builds the network and the pathfinder, runs the
    simulation, and prints the raw output moves. Depending on the flags
    provided in ``args``, it may also print a colorized per-turn terminal
    visualisation, print aggregate simulation metrics, and open the Pygame
    graphical renderer. The Pygame renderer is skipped when the simulation
    uses 500 drones or more, to avoid freezing the window.

    Args:
        args: Parsed command-line arguments, as returned by
            :func:`parse_args`.
    """
    parser = Parser()
    network = parser.parse_file(str(args.map))
    pathfinder = Pathfinder(network)
    simulation = Simulation(network, pathfinder)
    output = simulation.run()

    print()
    for line in output:
        print(line)

    if args.terminal:
        print(f"\n{BOLD}{CYAN}--- Terminal visualisation ---{RESET}:\n")
        terminal = TerminalRenderer(network)
        terminal.display(output)
    if args.metrics:
        metrics = simulation.get_metrics()
        print(f"\n{BOLD}{CYAN}--- Simulation Metrics ---{RESET}:\n")
        for key, value in metrics.items():
            formatted_key = f"{MAGENTA}-{key}{RESET}"
            if isinstance(value, float):
                formatted_val = f"{GREEN}{value:.2f}{RESET}"
            else:
                formatted_val = f"{GREEN}{value}{RESET}"
            print(f" {formatted_key}: {formatted_val}")
        print()
    if args.pygame:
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
    args = parse_args()
    try:
        main(args)
    except FileNotFoundError:
        print(f"Error: file not found: {args.map}", file=sys.stderr)
        sys.exit(1)
    except IsADirectoryError:
        print(f"Error: {args.map} is a directory", file=sys.stderr)
        sys.exit(1)
    except PermissionError:
        print(f"Error: permission denied for {args.map}", file=sys.stderr)
        sys.exit(1)
    except UnicodeDecodeError:
        print(f"Error: {args.map} is not a valid text file", file=sys.stderr)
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
