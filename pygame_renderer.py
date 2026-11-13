import os
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import pygame
import sys
import math
from network import Network
from zone import Zone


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
}

WINDOW_WIDTH = 1000
WINDOW_HEIGHT = 1000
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


class PygameRenderer:
    def __init__(self, network: Network) -> None:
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

            width_pixels = (self.max_x - self.min_x) * SCALE
            height_pixels = (self.max_y - self.min_y) * SCALE

            self.offset_x = (WINDOW_WIDTH - width_pixels) // 2
            self.offset_y = (WINDOW_HEIGHT - height_pixels) // 2

        self.camera_x = 0
        self.camera_y = 0

    def _get_pixel_pos(self, zone: Zone) -> tuple[int, int]:
        px = (zone.x - self.min_x) * SCALE + self.offset_x + self.camera_x
        py = (self.max_y - zone.y) * SCALE + self.offset_y + self.camera_y
        return (px, py)

    def _get_dest_pixel_pos(self, dest: str) -> tuple[int, int]:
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
        pygame.init()
        screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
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

                animations = []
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
                            if event.unicode == '+' or event.key == pygame.K_KP_PLUS:
                                speed_multiplier = min(speed_multiplier * 2, 8)
                            if event.unicode == '-' or event.key == pygame.K_KP_MINUS:
                                speed_multiplier = max(speed_multiplier // 2, 1)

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

                    screen.fill(BG)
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

                    for drone_id, (pos_str, last_angle) in drone_states.items():
                        if drone_id not in moving_drone_ids:
                            px, py = self._get_dest_pixel_pos(pos_str)
                            current_pixels[drone_id] = (px, py, last_angle)

                    goal_px = self._get_dest_pixel_pos(self.network.end_hub_name)
                    delivered_count = 0
                    for d_id, (cx, cy, _) in current_pixels.items():
                        dist_sq = (cx - goal_px[0]) ** 2 + (cy - goal_px[1]) ** 2
                        if dist_sq < 100:
                            delivered_count += 1

                    self._draw_drones(screen, current_pixels)

                    hud_status = "PAUSED" if is_paused else f"Turn: {turn_num}"
                    self._draw_hud(
                        screen, hud_status, delivered_count, self.network.nb_drones, speed_multiplier
                    )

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

                screen.fill(BG)
                self._draw_graph(screen)
                self._draw_legend(screen)
                
                self._draw_hud(
                    screen, f"Turn: {len(output)}", self.network.nb_drones, self.network.nb_drones, speed_multiplier
                )

                font = pygame.font.SysFont(None, 72, bold=True)
                text = font.render("SUCCESS", True, (100, 255, 100))
                text_rect = text.get_rect(
                    center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2)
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
                    center=(WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2 + 60)
                )
                screen.blit(sub_text, sub_rect)

                pygame.display.flip()
                clock.tick(60)

            if restart:
                continue

    def _draw_hud(
        self, screen: pygame.Surface, turn_status: str, delivered: int, total: int, speed: int
    ) -> None:
        hud_surface = pygame.Surface((WINDOW_WIDTH, 60), pygame.SRCALPHA)
        hud_surface.fill((0, 0, 0, 180))
        screen.blit(hud_surface, (0, 0))

        title_font = pygame.font.SysFont(None, 28, bold=True)
        info_font = pygame.font.SysFont(None, 22)

        title_text = title_font.render("FLY-IN SIMULATION", True, (255, 255, 255))
        screen.blit(title_text, (20, 15))

        speed_text = info_font.render(f"Speed: {speed}x", True, (255, 200, 100))
        turn_text = info_font.render(turn_status, True, (200, 200, 200))
        delivered_text = info_font.render(
            f"Delivered: {delivered} / {total}", True, (100, 255, 100)
        )

        screen.blit(speed_text, (WINDOW_WIDTH - 450, 20))
        screen.blit(turn_text, (WINDOW_WIDTH - 300, 20))
        screen.blit(delivered_text, (WINDOW_WIDTH - 150, 20))

        pygame.draw.line(screen, (100, 100, 100), (0, 60), (WINDOW_WIDTH, 60), 2)

    def _draw_legend(self, screen: pygame.Surface) -> None:
        font = pygame.font.SysFont(None, 18)
        start_x = WINDOW_WIDTH - 260
        start_y = WINDOW_HEIGHT - 180

        legend_surface = pygame.Surface((250, 160), pygame.SRCALPHA)
        legend_surface.fill((0, 0, 0, 200))
        screen.blit(legend_surface, (start_x, start_y))

        pygame.draw.rect(screen, (100, 100, 100), (start_x, start_y, 250, 160), 1)

        items = [
            ("Normal", (0, 0, 0)),
            ("Restricted", COLOR_MAP["yellow"]),
            ("Priority", COLOR_MAP["cyan"]),
            ("Blocked", COLOR_MAP["red"]),
        ]

        for i, (label, color) in enumerate(items):
            y_pos = start_y + 20 + (i * 22)
            pygame.draw.circle(screen, DEFAULT_COLOR, (start_x + 25, y_pos), 10)
            pygame.draw.circle(screen, color, (start_x + 25, y_pos), 10, 3)

            text = font.render(label, True, (255, 255, 255))
            screen.blit(text, (start_x + 50, y_pos - 8))

        controls1 = font.render("Arrows: Pan | Space: Pause", True, (150, 150, 150))
        controls2 = font.render("+/-: Speed | R: Restart", True, (150, 150, 150))
        
        screen.blit(controls1, (start_x + 15, start_y + 115))
        screen.blit(controls2, (start_x + 15, start_y + 135))

    def _draw_graph(self, screen: pygame.Surface) -> None:
        font = pygame.font.SysFont(None, 20)

        for conn in self.network.connections:
            zone1 = self.network.get_zone(conn.zone1_name)
            zone2 = self.network.get_zone(conn.zone2_name)
            pos1 = self._get_pixel_pos(zone1)
            pos2 = self._get_pixel_pos(zone2)
            pygame.draw.line(screen, LINE, pos1, pos2, 4)

        for zone in self.network.zones.values():
            pos = self._get_pixel_pos(zone)
            if zone.color and zone.color != "none":
                color = COLOR_MAP.get(zone.color.lower(), DEFAULT_COLOR)
            else:
                if zone.zone_kind == "start":
                    color = COLOR_MAP["green"]
                elif zone.zone_kind == "end":
                    color = COLOR_MAP["red"]
                else:
                    color = DEFAULT_COLOR

            border_color = (0, 0, 0)
            if zone.zone_type == "restricted":
                border_color = COLOR_MAP["yellow"]
            elif zone.zone_type == "priority":
                border_color = COLOR_MAP["cyan"]
            elif zone.zone_type == "blocked":
                border_color = COLOR_MAP["red"]

            pygame.draw.circle(screen, color, pos, 45)
            pygame.draw.circle(screen, border_color, pos, 45, 3)

            luminance = 0.299 * color[0] + 0.587 * color[1] + 0.114 * color[2]
            text_color = (0, 0, 0) if luminance > 128 else (255, 255, 255)

            text = font.render(zone.name, True, text_color)
            text_rect = text.get_rect(center=pos)
            screen.blit(text, text_rect)

    def _draw_drones(
        self, screen: pygame.Surface, positions: dict[int, tuple[int, int, float]]
    ) -> None:
        for drone_id, (px, py, angle) in positions.items():
            color = DRONE_COLOR[drone_id % len(DRONE_COLOR)]

            stagger = ((drone_id - 1) % 5 - 2) * 10

            px += int(math.cos(angle) * stagger)
            py += int(math.sin(angle) * stagger)

            base_points = [
                pygame.math.Vector2(10, 0),
                pygame.math.Vector2(-8, 7),
                pygame.math.Vector2(-8, -7),
            ]

            rotated_points = []
            for p in base_points:
                p_rotated = p.rotate_rad(angle)
                rotated_points.append((px + p_rotated.x, py + p_rotated.y))

            pygame.draw.polygon(screen, color, rotated_points)
            pygame.draw.polygon(screen, (0, 0, 0), rotated_points, 1)
