from src.core.parser import Parser
from src.core.pathfinder import Pathfinder
from src.core.simulation import Simulation

parser = Parser()
network = parser.parse_file("maps/easy/01_linear_path.txt")
connection = network.get_connections_from("start")
pathfinder = Pathfinder(network)
sim = Simulation(network, pathfinder)

output = sim.run()

for i, line in enumerate(output, 1):
    print(f"T{i}: {line}")

print(f"\nTurns executes {sim.turns}")
print(f"Lignes dans output: {len(sim.output)}")

for k, v in sim.get_metrics().items():
    print(f"{k}: {v}")
