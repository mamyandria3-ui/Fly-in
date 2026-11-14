*This project has been created as part of the 42 curriculum by <login1>[, <login2>[, <login3>[...]]].*

# Fly-in — Drone Routing Simulation

## Description

**Fly-in** is a turn-based drone routing simulator written in Python. Given a
network of interconnected zones (the "map"), the program routes a fleet of
drones from a unique **start hub** to a unique **end hub** while respecting
zone capacities, connection capacities, zone movement costs, and delivering
every drone in the **fewest possible simulation turns**.

The project explores:

- **Graph pathfinding** with weighted movement costs (Dijkstra with per-edge
  penalties).
- **Turn-based scheduling** under capacity constraints (zones and
  connections).
- **Conflict avoidance** between simultaneous drone moves.
- **Multi-path distribution** to maximize throughput.
- **Visual feedback** through both ANSI-colored terminal output and an
  animated Pygame interface.

The simulator is fully object-oriented, type-checked with `mypy`, linted
with `flake8`, and documented with PEP 257-compliant docstrings.

---

## Features

| Feature | Description |
|---------|-------------|
| **Parser** | Validates and builds the network from a text-based map file. |
| **Pathfinder** | Dijkstra-based, returns up to `k` distinct weighted paths. |
| **Scheduler** | Reservation-based turn planner that respects all capacities. |
| **Simulation engine** | Executes the schedule turn by turn, outputs a log per turn. |
| **Terminal renderer** | Colorized per-turn output using ANSI escape codes. |
| **Pygame renderer** | Animated 2D visualization of zones, connections, and drones. |
| **Metrics** | Built-in aggregator for total turns, average, throughput, and total path cost. |
| **CLI** | `--map`, `--visual`, `--pygame`, `--metrics` flags. |

---

## Instructions

### Requirements

- Python **3.10 or later**
- The dependencies listed in `requirements.txt`:
  ```
  pydantic>=2.5.0
  pygame>=2.5.0
  flake8-docstrings==1.7.0
  mypy>=1.8.0
  ```
- `make` (optional but recommended, for the provided Makefile)

### Installation

A virtual environment is strongly recommended:

```bash
make install
```

This creates a `.venv/` and installs all dependencies. If you prefer manual
setup:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Usage

Run the simulator on a map file:

```bash
make run                                  # default map
make run MAP=maps/medium/02_fork.txt      # custom map
```

Or directly:

```bash
python3 main.py --map <path_to_map> [--visual] [--pygame] [--metrics]
```

| Flag | Effect |
|------|--------|
| `--map <path>` | Path to the map file to simulate (defaults to `maps/easy/01_linear_path.txt`). |
| `--visual` | Adds a colored per-turn terminal visualization. |
| `--pygame` | Opens an interactive Pygame window animating the simulation. |
| `--metrics` | Prints aggregated simulation metrics at the end. |

**Pygame controls:**

- `← ↑ → ↓` — pan the camera
- `Space` — pause / resume
- `+` / `-` — speed up / slow down
- `R` — replay the simulation
- `Esc` — quit

### Other Makefile targets

```bash
make debug        # run under pdb
make lint         # flake8 + mypy with strict flags
make lint-strict  # flake8 + mypy --strict
make clean        # remove caches and .venv
make help         # list all available targets
```

---

## Map file format

A map file is a plain-text file. Each meaningful line (comments starting
with `#` and blank lines are ignored) declares either the number of drones,
a zone, or a connection.

```text
nb_drones: 5
start_hub: hub 0 0 [color=green]
end_hub: goal 10 10 [color=yellow]
hub: roof1 3 4 [zone=restricted color=red]
hub: roof2 6 2 [zone=normal color=blue]
hub: corridorA 4 3 [zone=priority color=green max_drones=2]
hub: tunnelB 7 4 [zone=normal color=red]
hub: obstacleX 5 5 [zone=blocked color=gray]
connection: hub-roof1
connection: hub-corridorA
connection: roof1-roof2
connection: roof2-goal
connection: corridorA-tunnelB [max_link_capacity=2]
connection: tunnelB-goal
```

### Zone types

| Type | Cost | Behavior |
|------|------|----------|
| `normal` | 1 turn | Standard zone (default). |
| `priority` | 1 turn | Preferred by the pathfinder (small discount). |
| `restricted` | 2 turns | Movement takes 2 turns; the drone must arrive and cannot wait on the connection. |
| `blocked` | ∞ | Inaccessible; no path may use it. |

### Metadata

- **Zones:** `zone=<type>`, `color=<name>`, `max_drones=<positive_int>`.
- **Connections:** `max_link_capacity=<positive_int>`.

`max_drones` is ignored on `start_hub` and `end_hub` (both have unlimited
capacity by design).

---

## Example — Input & Expected Output

### Example input (`maps/easy/01_linear_path.txt`)

```text
nb_drones: 2
start_hub: start 0 0 [color=green]
end_hub: goal 6 0 [color=red]
hub: a 2 0 [color=blue]
hub: b 4 0 [color=blue]
connection: start-a
connection: a-b
connection: b-goal
```

### Example output

```text
D1-a D2-a
D1-b D2-b
D1-goal D2-goal
```

Each line is one simulation turn. Moves have the form `D<id>-<zone>` for a
drone entering a zone, or `D<id>-<zone1>-<zone2>` for a drone in transit on
a connection toward a restricted zone. Drones that do not move in a given
turn are omitted.

### Example with metrics

```bash
$ make run MAP=maps/easy/01_linear_path.txt FLAGS="--metrics"
D1-a D2-a
D1-b D2-b
D1-goal D2-goal

--- Simulation Metrics ---
 - total_turns: 3
 - drones_delivered: 2
 - drones_total: 2
 - avg_turns_per_drone: 3.00
 - total_path_cost: 6.00
 - drones_per_turn: 0.67
```

---

## Algorithm Choices & Implementation Strategy

The simulator is split into five independent layers (parsing, modeling,
pathfinding, planning, and rendering), each with a single responsibility.

### 1. Parsing (`parser.py`)

A line-based parser validates each directive (`nb_drones`, `start_hub`,
`end_hub`, `hub`, `connection`) and raises a descriptive `ParseError`
carrying the line number and cause. It also enforces the first meaningful
line to be `nb_drones:`, and checks for duplicates (zones, connections,
start/end hubs).

### 2. Graph model (`network.py`, `zone.py`, `connection.py`)

The network is stored as:

- a `dict[str, Zone]` for constant-time zone lookup,
- a `list[Connection]` for global iteration,
- an `adjacency_list: dict[str, list[Connection]]` for fast neighbor access.

Capacity checks are encapsulated in the models (`Zone.is_full`,
`Connection.is_full`) and the start/end zones override the capacity rule
to allow unlimited drones.

### 3. Pathfinding (`pathfinder.py`)

The shortest path is computed with **Dijkstra's algorithm** using a binary
heap. Each zone contributes a movement cost derived from its type:

- `priority` zones receive a small discount (`-0.1`) to act as tie-breakers
  that push traffic toward them,
- `restricted` zones cost `2`,
- `blocked` zones are skipped entirely.

To avoid all drones converging on a single optimal path,
`find_multiple_paths(start, end, k=3)` runs Dijkstra `k` times and multiplies
the penalty of every edge used in the previous run by `10.0`. This greedy
edge-penalization yields **k distinct paths** at low cost.

### 4. Turn planning (`simulation.py`)

The core scheduling strategy is **reservation-based planning**:

1. For each drone, generate up to 3 candidate paths from the start to the end.
2. For each candidate, simulate the trip turn by turn while maintaining a
   global reservation table `(zone_or_connection_id, turn) -> count`.
3. Skip a turn (`wait_key`) whenever the next zone or the connection used
   to reach it is already at capacity for the relevant turn.
4. For restricted zones, reserve **both** the connection (2 turns) **and**
   the destination zone's arrival turn, so the drone never waits on the
   connection.
5. Pick the candidate whose **finish turn** is the smallest, then commit its
   reservations so subsequent drones take them into account.

This greedy per-drone selection has **O(D · P · L)** complexity, with `D`
the number of drones, `P` the number of candidate paths (`k = 3`), and `L`
the average path length. For typical maps this runs in well under a second.

### 5. Turn execution (`simulation.py`)

`_execute_turn()` processes drones in two passes:

- **Start of scheduled moves:** drones begin entering zones or connections,
  updating capacities on both sides.
- **In-transit completion:** drones whose transit finishes this turn reach
  their destination, free the connection, and are marked `delivered` if
  they reach the end hub.

Drones that were delivered or are still in transit are simply skipped,
which keeps each turn **O(D)**.

### Complexity summary

| Phase | Time complexity | Space |
|-------|-----------------|-------|
| Parsing | O(L) with L = lines | O(V + E) |
| Dijkstra (one path) | O((V + E) log V) | O(V + E) |
| Multiple paths | O(k · (V + E) log V) | O(k · V) |
| Planning (all drones) | O(D · k · V) | O(D · V) |
| Execution | O(T · D) | O(D) |

Where `V` = zones, `E` = connections, `D` = drones, `T` = turns.

### Caching

- Adjacency is computed once at load time (`adjacency_list`), so neighbor
  lookups are **O(1)**.
- The list of candidate paths per drone is computed once and reused across
  all scheduling attempts.
- Reservation tables are copied only when trying a candidate path, so the
  committed state is never mutated during exploration.

---

## Visual Representation

The subject requires visual feedback. Two complementary renderers are
provided, selectable through `--visual` and `--pygame`.

### 1. Terminal renderer (`terminal_renderer.py`)

ANSI-colored output, one block per turn:

```
Turn 1: D1-a D2-a
Turn 2: D1-b D2-b
Turn 3: D1-goal D2-goal
```

Colors are picked from the zone's `color=` metadata when defined, and fall
back to a type-based palette:

- **start / end** → green
- **priority** → cyan
- **restricted** → yellow
- **blocked** → red
- **normal** → blue

Drones in transit on a connection are rendered in magenta. Empty turns are
shown with a `(no movement)` hint in yellow, so the reviewer can still
follow the rhythm of the simulation.

**UX benefits:** zero dependency, readable in any terminal, ideal for
long-running simulations with many drones, and easy to pipe to a log file.

### 2. Pygame renderer (`pygame_renderer.py`)

An interactive 2D window that animates every drone along its path:

- Zones are circles, sized and positioned from the map's coordinates,
  colored by their `color=` metadata or type.
- Connections are drawn as lines between zone centers.
- Drones are rotated triangles, staggered by ID so that multiple drones
  sharing a position remain distinguishable.
- A HUD bar shows the current turn, delivered count, total count, and speed.
- A legend explains zone-type colors and controls.
- Delivered drones are counted when they get close enough to the end hub,
  giving immediate visual feedback on throughput.

**UX benefits:** makes bottlenecks (e.g. restricted zones, narrow
connections) immediately visible, allows the user to pan, zoom-by-speed,
pause, and replay, and turns a dry log into an intuitive animation of the
routing strategy.

Both renderers receive the same `output: list[str]` from the simulation,
which keeps the rendering layer fully decoupled from the algorithm.

---

## Resources

### References

- **Python documentation** — <https://docs.python.org/3/>
- **PEP 257 – Docstring Conventions** — <https://peps.python.org/pep-0257/>
- **Google Python Style Guide** — <https://google.github.io/styleguide/pyguide.html>
- **Dijkstra's algorithm (Wikipedia)** — <https://en.wikipedia.org/wiki/Dijkstra%27s_algorithm>
- **Pydantic v2 documentation** — <https://docs.pydantic.dev/>
- **Pygame documentation** — <https://www.pygame.org/docs/>
- **Mypy documentation** — <https://mypy.readthedocs.io/>
- **Flake8 documentation** — <https://flake8.pycqa.org/>
- **ANSI escape codes reference** —
  <https://en.wikipedia.org/wiki/ANSI_escape_code>

### Use of AI

AI assistance was used **as a support tool**, not as a replacement for
understanding. Every generated suggestion was reviewed, tested, and
discussed with peers before being integrated.

| Task | Tool | Part of the project |
|------|------|---------------------|
| **Docstrings generation** | Claude (Anthropic) | `zone.py`, `drone.py`, `connection.py`, `errors.py`, `network.py`, `parser.py`, `pathfinder.py`, `simulation.py`, `terminal_renderer.py`, `pygame_renderer.py`, `main.py`. The AI produced PEP 257 / Google-style docstrings from the existing code; every docstring was reviewed line by line and adjusted for accuracy. |
| **README.md drafting** | Claude (Anthropic) | This file. The structure follows the 42 README requirements; the algorithm descriptions were written by the team and reformulated with the AI for clarity. |
| **Algorithm design discussions** | Claude (Anthropic) | Brainstorming on the reservation-based scheduler (capacity tables, restricted-zone two-turn handling, tie-breaking with penalties). The AI proposed alternatives; the team chose and implemented the final design. |
| **Debugging** | Claude (Anthropic) | Help interpreting `mypy` and `flake8` errors, and explaining edge cases in the parser (metadata brackets, duplicate connections). |
| **Not used for** | — | Core logic, data structures, capacity rules, pathfinding implementation, and rendering were all written and validated by the team. |

Per the 42 AI guidelines, the team can **explain and justify every part of
the code** during peer evaluation.

---

## Project structure

```
.
├── Makefile
├── README.md
├── requirements.txt
├── main.py                 # CLI entry point
├── parser.py               # Map file parser
├── network.py              # Graph model (zones + connections)
├── zone.py                 # Zone model
├── connection.py           # Connection model
├── drone.py                # Drone model
├── pathfinder.py           # Dijkstra-based multi-path finder
├── simulation.py           # Reservation-based scheduler + engine
├── terminal_renderer.py    # ANSI-colored terminal output
├── pygame_renderer.py      # Interactive Pygame animation
├── errors.py               # Custom exceptions
└── maps/                   # Provided test maps
    ├── easy/
    ├── medium/
    └── hard/
```

---

## Technical choices

- **Pydantic v2** for the data models (`Zone`, `Connection`, `Drone`):
  automatic validation, immutability of field definitions, and clean
  `Field(default_factory=...)` for collections.
- **`heapq`** for Dijkstra: the standard library is fast and dependency-free.
- **`dict[str, Zone]`** for zones: O(1) lookups, stable iteration order.
- **Reservation table keyed by `(identifier, turn)`**: constant-time
  capacity checks, easy to copy per candidate path.
- **Two renderers fed by the same `output` list**: the simulation never
  knows about colors or pixels — rendering is a pure post-processing step.

---

## License

This project is part of the 42 curriculum and is provided for educational
purposes. See the 42 school guidelines for usage restrictions.