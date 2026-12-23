"""Pygame-based graphical renderer for the drone routing system.

This module defines the :class:`PygameRenderer` class, which replays a
simulation output as an animated graph inside a Pygame window. Zones are
drawn as colored circles (with borders reflecting their type), connections
as lines, and drones as numbered circles. The renderer supports panning,
pausing, speed adjustment, and replay, and displays a HUD and a legend.
"""

import os
import sys
import math

from network import Network
from zone import Zone

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"

import pygame  # noqa: E402


class PygameRenderer:
    """Replay simulation output as an animated 2D graph in Pygame.

    The renderer computes the pixel coordinates of every zone from the
    network's map coordinates, then plays back the simulation turn by turn,
    animating drone movements between zones and along connections. Interaction
    is provided through the keyboard (pan, pause, speed, restart, quit).

    Attributes:
        network: The :class:`Network` being rendered.
        min_x: Minimum X coordinate among zones (used for scaling).
        max_x: Maximum X coordinate among zones (used for scaling).
        min_y: Minimum Y coordinate among zones (used for scaling).
        max_y: Maximum Y coordinate among zones (used for scaling).
        offset_x: Horizontal pixel offset used to center the graph.
        offset_y: Vertical pixel offset used to center the graph.
        camera_x: Current horizontal camera panning offset in pixels.
        camera_y: Current vertical camera panning offset in pixels.
    """

    COLOR_MAP: dict[str, tuple[int, int, int]] = {
        "black": (0, 0, 0),
        "red": (255, 0, 0),
        "green": (0, 255, 0),
        "yellow": (255, 255, 0),
        "blue": (0, 0, 255),
        "magenta": (255, 0, 255),
        "cyan": (0, 255, 255),
        "white": (255, 255, 255),
        "gray": (128, 128, 128),
        "grey": (128, 128, 128),
        "orange": (255, 165, 0),
        "purple": (128, 0, 128),
        "brown": (165, 42, 42),
        "lime": (50, 205, 50),
        "gold": (255, 215, 0),
        "maroon": (128, 0, 0),
        "darkred": (139, 0, 0),
        "violet": (238, 130, 238),
        "crimson": (220, 20, 60),
    }

    WINDOW_WIDTH = 1280
    WINDOW_HEIGHT = 720
    SCALE = 150
    PADDING = 100

    BG = (30, 30, 30)
    LINE = (100, 100, 100)
    DRONE_COLOR = [
        (255, 0, 0),
        (0, 255, 0),
        (0, 0, 255),
        (255, 255, 0),
        (255, 0, 255),
    ]
    DEFAULT_COLOR = (200, 200, 200)

    DRONE_RADIUS = 8
    STAGGER_STEP = 16

    def __init__(self, network: Network) -> None:
        """Initialize the renderer and compute the graph's pixel layout.

        Computes the bounding box of the network's zones and derives the
        offsets needed to center the graph in the window. If the network has
        no zones, all bounds and offsets default to ``0``.

        Args:
            network: The :class:`Network` whose zones and connections are
                rendered.
        """
        self.network = network

        if not self.network.zones:
            self.min_x = self.max_x = self.min_y = self.max_y = 0
            self.offset_x = 0
            self.offset_y = 0
        else:
            self.min_x = min(zone.x for zone in self.network.zones.values())
            self.max_x = max(zone.x for zone in self.network.zones.values())
            self.min_y = min(zone.y for zone in self.network.zones.values())
            self.max_y = max(zone.y for zone in self.network.zones.values())

            width_pixels = (self.max_x - self.min_x) * self.SCALE
            height_pixels = (self.max_y - self.min_y) * self.SCALE

            self.offset_x = (self.WINDOW_WIDTH - width_pixels) // 2
            self.offset_y = (self.WINDOW_HEIGHT - height_pixels) // 2

        self.camera_x = 0
        self.camera_y = 0

    def _get_pixel_pos(self, zone: Zone) -> tuple[int, int]:
        """Convert a zone's map coordinates into window pixel coordinates.

        Args:
            zone: The :class:`Zone` to convert.

        Returns:
            A ``(x, y)`` tuple of integers in window pixel coordinates,
            accounting for centering offsets and the current camera position.
        """
        px = (zone.x - self.min_x) * self.SCALE + self.offset_x + self.camera_x
        py = (self.max_y - zone.y) * self.SCALE + self.offset_y + self.camera_y
        return (px, py)

    def _get_dest_pixel_pos(self, dest: str) -> tuple[int, int]:
        """Return the pixel position of a move destination.

        If ``dest`` is a zone name, its pixel position is returned. If it is
        a connection identifier of the form ``"zone1-zone2"`` (in either
        order), the midpoint between the two zones is returned. Otherwise,
        ``(0, 0)`` is returned.

        Args:
            dest: A destination string, either a zone name or a connection
                identifier.

        Returns:
            A ``(x, y)`` tuple of integers in window pixel coordinates.
        """
        if dest in self.network.zones:
            return self._get_pixel_pos(self.network.get_zone(dest))

        for conn in self.network.connections:
            if (
                dest == f"{conn.zone1_name}-{conn.zone2_name}"
                or dest == f"{conn.zone2_name}-{conn.zone1_name}"
            ):
                z1 = self.network.get_zone(conn.zone1_name)
                z2 = self.network.get_zone(conn.zone2_name)
                px1, py1 = self._get_pixel_pos(z1)
                px2, py2 = self._get_pixel_pos(z2)
                return ((px1 + px2) // 2, (py1 + py2) // 2)
        return (0, 0)

    def display(self, output: list[str]) -> None:
        """Run the interactive Pygame window and replay the simulation.

        Opens a Pygame window and plays the simulation turn by turn, animating
        each drone move. Handles user input for panning (arrow keys), pausing
        (space), speed control (``+`` / ``-``), restart (``R``), and quit
        (``ESC`` or window close). At the end of the replay, a success screen
        is displayed until the user restarts or quits.

        Args:
            output: The list of per-turn strings produced by the simulation,
                where each non-empty string contains space-separated moves in
                the ``"D<id>-<dest>"`` format.
        """
        pygame.init()
        screen = pygame.display.set_mode((self.WINDOW_WIDTH,
                                          self.WINDOW_HEIGHT))
        pygame.display.set_caption("Fly-in Simulation")
        clock = pygame.time.Clock()

        while True:
            self.camera_x = 0
            self.camera_y = 0
            speed_multiplier = 1

            drone_states: dict[int, tuple[str, float]] = {
                i: (self.network.start_hub_name, 0.0)
                for i in range(1, self.network.nb_drones + 1)
            }
            is_paused = False
            restart = False

            for turn_num, turn_line in enumerate(output, start=1):
                moves: list[tuple[int, str]] = []
                if turn_line:
                    for move in turn_line.split(" "):
                        parts = move.split("-", 1)
                        drone_id = int(parts[0][1:])
                        dest = parts[1]
                        moves.append((drone_id, dest))

                animations: list[tuple[int, str, str, float]] = []
                for drone_id, dest in moves:
                    start_str, _ = drone_states[drone_id]
                    start_px = self._get_dest_pixel_pos(start_str)
                    end_px = self._get_dest_pixel_pos(dest)
                    dx = end_px[0] - start_px[0]
                    dy = end_px[1] - start_px[1]
                    angle = math.atan2(dy, dx)
                    animations.append((drone_id, start_str, dest, angle))

                f = 0
                while f <= 60:
                    for event in pygame.event.get():
                        if event.type == pygame.QUIT:
                            pygame.quit()
                            sys.exit()
                        if event.type == pygame.KEYDOWN:
                            if event.key == pygame.K_ESCAPE:
                                pygame.quit()
                                sys.exit()
                            if event.key == pygame.K_SPACE:
                                is_paused = not is_paused
                            if event.key == pygame.K_r:
                                restart = True
                                break
                            if (event.unicode == '+'
                                    or event.key == pygame.K_KP_PLUS):
                                speed_multiplier = min(speed_multiplier * 2, 8)
                            if (event.unicode == '-'
                                    or event.key == pygame.K_KP_MINUS):
                                speed_multiplier = max(
                                    speed_multiplier // 2, 1)

                    if restart:
                        break

                    keys = pygame.key.get_pressed()
                    if keys[pygame.K_LEFT]:
                        self.camera_x += 8
                    if keys[pygame.K_RIGHT]:
                        self.camera_x -= 8
                    if keys[pygame.K_UP]:
                        self.camera_y += 8
                    if keys[pygame.K_DOWN]:
                        self.camera_y -= 8

                    if not is_paused:
                        f += speed_multiplier

                    screen.fill(self.BG)
                    self._draw_graph(screen)
                    self._draw_legend(screen)

                    current_pixels: dict[int, tuple[int, int, float]] = {}
                    moving_drone_ids = [a[0] for a in animations]

                    for drone_id, start_str, dest, angle in animations:
                        start_px = self._get_dest_pixel_pos(start_str)
                        end_px = self._get_dest_pixel_pos(dest)

                        t = min(f / 60, 1.0)
                        curr_x = int(start_px[0] * (1 - t) + end_px[0] * t)
                        curr_y = int(start_px[1] * (1 - t) + end_px[1] * t)
                        current_pixels[drone_id] = (curr_x, curr_y, angle)

                    for drone_id, (pos_str, last_angle) in (
                            drone_states.items()):
                        if drone_id not in moving_drone_ids:
                            px, py = self._get_dest_pixel_pos(pos_str)
                            current_pixels[drone_id] = (px, py, last_angle)

                    goal_px = self._get_dest_pixel_pos(
                        self.network.end_hub_name)
                    delivered_count = 0
                    for d_id, (cx, cy, _) in current_pixels.items():
                        dist_sq = (
                            (cx - goal_px[0]) ** 2
                            + (cy - goal_px[1]) ** 2)
                        if dist_sq < 100:
                            delivered_count += 1

                    self._draw_drones(screen, current_pixels)

                    hud_status = "PAUSED" if is_paused else f"Turn: {turn_num}"
                    self._draw_hud(screen,
                                   hud_status,
                                   delivered_count,
                                   self.network.nb_drones,
                                   speed_multiplier)

                    pygame.display.flip()
                    clock.tick(60)

                if restart:
                    break

                for drone_id, dest in moves:
                    anim = next(a for a in animations if a[0] == drone_id)
                    drone_states[drone_id] = (dest, anim[3])

            if restart:
                continue

            success_running = True
            while success_running:
                for event in pygame.event.get():
                    if event.type == pygame.QUIT:
                        pygame.quit()
                        sys.exit()
                    if event.type == pygame.KEYDOWN:
                        if event.key == pygame.K_ESCAPE:
                            pygame.quit()
                            sys.exit()
                        if event.key == pygame.K_r:
                            success_running = False
                            restart = True
                            break

                if restart:
                    break

                screen.fill(self.BG)
                self._draw_graph(screen)
                self._draw_legend(screen)

                self._draw_hud(screen,
                               f"Turn: {len(output)}",
                               self.network.nb_drones,
                               self.network.nb_drones,
                               speed_multiplier)

                font = pygame.font.SysFont(None, 72, bold=True)
                text = font.render("SUCCESS", True, (100, 255, 100))
                text_rect = text.get_rect(
                    center=(self.WINDOW_WIDTH // 2, self.WINDOW_HEIGHT // 2)
                )

                bg_rect = text_rect.inflate(40, 20)
                bg_surface = pygame.Surface(
                    (bg_rect.width, bg_rect.height), pygame.SRCALPHA
                )
                bg_surface.fill((0, 0, 0, 200))
                screen.blit(bg_surface, bg_rect)
                pygame.draw.rect(screen, (100, 255, 100), bg_rect, 2)

                screen.blit(text, text_rect)

                sub_font = pygame.font.SysFont(None, 32)
                sub_text = sub_font.render(
                    "Press R to Replay or ESC to Quit", True, (200, 200, 200)
                )
                sub_rect = sub_text.get_rect(
                    center=(self.WINDOW_WIDTH // 2,
                            self.WINDOW_HEIGHT // 2 + 60)
                )
                screen.blit(sub_text, sub_rect)

                pygame.display.flip()
                clock.tick(60)

            if restart:
                continue

    def _draw_hud(self,
                  screen: pygame.Surface,
                  turn_status: str,
                  delivered: int,
                  total: int,
                  speed: int) -> None:
        """Draw the top heads-up display (HUD) bar.

        Renders a semi-transparent bar showing the simulation title, current
        speed, turn/status label, and the delivered-drones count.

        Args:
            screen: The Pygame surface to draw onto.
            turn_status: Text describing the current turn or state (e.g.
                ``"Turn: 12"`` or ``"PAUSED"``).
            delivered: Number of drones already delivered.
            total: Total number of drones in the simulation.
            speed: Current speed multiplier applied to the animation.
        """
        hud_surface = pygame.Surface((self.WINDOW_WIDTH, 60), pygame.SRCALPHA)
        hud_surface.fill((0, 0, 0, 180))
        screen.blit(hud_surface, (0, 0))

        title_font = pygame.font.SysFont(None, 28, bold=True)
        info_font = pygame.font.SysFont(None, 22)

        title_text = title_font.render("FLY-IN SIMULATION",
                                       True,
                                       (255, 255, 255))
        screen.blit(title_text, (20, 15))

        speed_text = info_font.render(f"Speed: {speed}x",
                                      True,
                                      (255, 200, 100))
        turn_text = info_font.render(turn_status, True, (200, 200, 200))
        delivered_text = info_font.render(
            f"Delivered: {delivered} / {total}", True, (100, 255, 100)
        )

        screen.blit(speed_text, (self.WINDOW_WIDTH - 450, 20))
        screen.blit(turn_text, (self.WINDOW_WIDTH - 300, 20))
        screen.blit(delivered_text, (self.WINDOW_WIDTH - 150, 20))

        pygame.draw.line(screen,
                         (100, 100, 100),
                         (0, 60),
                         (self.WINDOW_WIDTH, 60),
                         2)

    def _draw_legend(self, screen: pygame.Surface) -> None:
        """Draw the legend panel in the bottom-right corner.

        The legend summarizes the zone-type color coding (normal, restricted,
        priority, blocked) and the keyboard controls.

        Args:
            screen: The Pygame surface to draw onto.
        """
        font = pygame.font.SysFont(None, 18)
        start_x = self.WINDOW_WIDTH - 260
        start_y = self.WINDOW_HEIGHT - 180

        legend_surface = pygame.Surface((250, 160), pygame.SRCALPHA)
        legend_surface.fill((0, 0, 0, 200))
        screen.blit(legend_surface, (start_x, start_y))

        pygame.draw.rect(screen,
                         (100, 100, 100),
                         (start_x, start_y, 250, 160),
                         1)

        items = [
            ("Normal", (0, 0, 0)),
            ("Restricted", self.COLOR_MAP["yellow"]),
            ("Priority", self.COLOR_MAP["cyan"]),
            ("Blocked", self.COLOR_MAP["red"]),
        ]

        for i, (label, color) in enumerate(items):
            y_pos = start_y + 20 + (i * 22)
            pygame.draw.circle(screen,
                               self.DEFAULT_COLOR,
                               (start_x + 25, y_pos),
                               10)
            pygame.draw.circle(screen, color, (start_x + 25, y_pos), 10, 3)

            text = font.render(label, True, (255, 255, 255))
            screen.blit(text, (start_x + 50, y_pos - 8))

        controls1 = font.render("Arrows: Pan | Space: Pause",
                                True,
                                (150, 150, 150))
        controls2 = font.render("+/-: Speed | R: Restart",
                                True,
                                (150, 150, 150))

        screen.blit(controls1, (start_x + 15, start_y + 115))
        screen.blit(controls2, (start_x + 15, start_y + 135))

    def _draw_graph(self, screen: pygame.Surface) -> None:
        """Draw all connections and zones of the network.

        Connections are drawn as lines between zone centers. Zones are drawn
        as filled circles whose fill color comes from the zone's ``color``
        attribute when set, or a kind-based default otherwise. Zones declaring
        ``color=rainbow`` are rendered as a static rainbow wheel. A border is
        drawn around each zone based on its type (yellow for restricted, cyan
        for priority, red for blocked). The zone name is rendered inside each
        circle, with a text color chosen for readability based on luminance.

        Args:
            screen: The Pygame surface to draw onto.
        """
        font = pygame.font.SysFont(None, 20)

        for conn in self.network.connections:
            zone1 = self.network.get_zone(conn.zone1_name)
            zone2 = self.network.get_zone(conn.zone2_name)
            pos1 = self._get_pixel_pos(zone1)
            pos2 = self._get_pixel_pos(zone2)
            pygame.draw.line(screen, self.LINE, pos1, pos2, 4)

        for zone in self.network.zones.values():
            pos = self._get_pixel_pos(zone)

            if zone.color == "rainbow":
                self._draw_rainbow_zone(screen, pos)
                text = font.render(zone.name, True, (0, 0, 0))
                text_rect = text.get_rect(center=pos)
                screen.blit(text, text_rect)
                continue

            if zone.color and zone.color != "none":
                color = self.COLOR_MAP.get(zone.color.lower(),
                                           self.DEFAULT_COLOR)
            else:
                if zone.zone_kind == "start":
                    color = self.COLOR_MAP["green"]
                elif zone.zone_kind == "end":
                    color = self.COLOR_MAP["red"]
                else:
                    color = self.DEFAULT_COLOR

            border_color = (0, 0, 0)
            if zone.zone_type == "restricted":
                border_color = self.COLOR_MAP["yellow"]
            elif zone.zone_type == "priority":
                border_color = self.COLOR_MAP["cyan"]
            elif zone.zone_type == "blocked":
                border_color = self.COLOR_MAP["red"]

            pygame.draw.circle(screen, color, pos, 45)
            pygame.draw.circle(screen, border_color, pos, 45, 3)

            luminance = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
            text_color = (0, 0, 0) if luminance > 128 else (255, 255, 255)

            text = font.render(zone.name, True, text_color)
            text_rect = text.get_rect(center=pos)
            screen.blit(text, text_rect)

    def _draw_rainbow_zone(self,
                           screen: pygame.Surface,
                           pos: tuple[float, float],
                           radius: int = 45) -> None:
        """Draw a zone as a static rainbow wheel.

        The circle is split into six 60-degree wedges, each filled with a
        different saturated hue. A black border is drawn on top to keep the
        zone readable against the background.

        Args:
            screen: The Pygame surface to draw onto.
            pos: Center of the zone in pixel coordinates.
            radius: Radius of the zone in pixels.
        """
        hues = [0, 60, 120, 180, 240, 300]
        for i, hue in enumerate(hues):
            color = pygame.Color(0)
            color.hsva = (hue, 100, 100, 100)
            start = math.radians(i * 60 - 90)
            end = math.radians((i + 1) * 60 - 90)
            points = [pos]
            for step in range(7):
                a = start + (end - start) * step / 6
                points.append((
                    pos[0] + radius * math.cos(a),
                    pos[1] + radius * math.sin(a),
                ))
            pygame.draw.polygon(screen, color, points)
        pygame.draw.circle(screen, (0, 0, 0), pos, radius, 2)

    def _draw_drones(self,
                     screen: pygame.Surface,
                     positions: dict[int, tuple[int, int, float]]) -> None:
        """Draw every drone as a small numbered circle.

        Each drone is rendered as a colored circle with its identifier
        printed inside. A stagger along the movement direction (based on the
        drone id) keeps drones visually separated while they travel along the
        same path or in the same direction. Lower ids are placed ahead, so
        drone 1 leads the formation.

        Args:
            screen: The Pygame surface to draw onto.
            positions: Mapping from drone id to a ``(x, y, angle)`` tuple,
                where ``x`` and ``y`` are pixel coordinates and ``angle`` is
                the movement direction in radians.
        """
        font = pygame.font.SysFont(None, 16, bold=True)

        for drone_id, (px, py, angle) in positions.items():
            color = self.DRONE_COLOR[drone_id % len(self.DRONE_COLOR)]

            stagger = (2 - (drone_id - 1) % 5) * self.STAGGER_STEP
            px += int(math.cos(angle) * stagger)
            py += int(math.sin(angle) * stagger)

            pygame.draw.circle(screen, color, (px, py), self.DRONE_RADIUS)
            pygame.draw.circle(screen, (0, 0, 0), (px, py),
                               self.DRONE_RADIUS, 2)

            text = font.render(str(drone_id), True, (0, 0, 0))
            text_rect = text.get_rect(center=(px, py))
            screen.blit(text, text_rect)
