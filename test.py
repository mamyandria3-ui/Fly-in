from src.core.parser import Parser
from src.core.pathfinder import Pathfinder
from src.core.simulation import Simulation

parser = Parser()
network = parser.parse_file("maps/easy/03_basic_capacity.txt")
pathfinder = Pathfinder(network)
sim = Simulation(network, pathfinder)

print(len(sim.drones))

start_zone = network.get_zone("start")
end_zone = network.get_zone("goal")
print(start_zone.current_drones)
print(end_zone.current_drones)

print(sim.drones[0].path)
print(sim.drones[1].path)

output = sim.run()

for line in output:
    print(line)

