import argparse
import sys
from pathlib import Path
from src.core.parser import Parser
from src.core.pathfinder import Pathfinder
from src.core.simulation import Simulation
from src.core.errors import FlyInError
from src.visualizer.terminal_renderer import TerminalRenderer


def parse_args() -> argparse.Namespace:
    root = Path(__file__).parent.parent
    parser = argparse.ArgumentParser(
        description="Fly-in drone routing simulation"
    )
    parser.add_argument(
        "--map",
        type=Path,
        default=root / "maps" / "easy" / "01_linear_path.txt",
        help="Path to the map file to simulate"
    )
    parser.add_argument(
        "--visual",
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
    parser = Parser()
    network = parser.parse_file(str(args.map))
    pathfinder = Pathfinder(network)
    simulation = Simulation(network, pathfinder)
    output = simulation.run()

    for line in output:
        print(line)

    if args.pygame:
        pass
    if args.visual:
        print("\n--- Terminal visualisation ---:\n")
        terminal = TerminalRenderer(network)
        terminal.display(output)
    if args.metrics:
        metrics = simulation.get_metrics()
        print("\n--- Simulation Metrics ---:\n")
        for key, value in metrics.items():
            if isinstance(value, float):
                print(f" {key}: {value:.2f}")
            else:
                print(f" {key}: {value}")


if __name__ == "__main__":
    args = parse_args()
    try:
        main(args)
    except FileNotFoundError:
        print(f"Error: file not found: {args.map}", file=sys.stderr)
        sys.exit(1)
    except FlyInError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
