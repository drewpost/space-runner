import os
# Helps on Retina / HiDPI displays in browser builds
os.environ["SDL_VIDEO_HIGHDPI_DISABLED"] = "1"

import asyncio  # Required for Pygbag
import pygame
import random
import math
import sys

# ---------- Settings ----------
WIDTH = 1200
HEIGHT = 800
FPS = 60

# ---------- Game state ----------
player = {
    "x": WIDTH // 2, "y": HEIGHT // 2, "speed": 6,
    "health": 100, "score": 0, "gems": 0,
    "shield": False, "shield_radius": 0, "shield_damage": 0,
    "drones": 0, "drone_damage": 0
}
bullets = []         # [x, y, vx, vy, type] where type can be None or "drone"
enemies = []         # [x, y, health, max_health, shooter]
enemy_bullets = []   # [x, y, vx, vy]
pickups = []         # [x, y]
spikes = []          # [x, y, vx, vy]

bullet_cooldown = 0
enemy_spawn_timer = 0
boss_spawned = False
boss = None          # [x, y, health, max_health, ability_timer]
shop_state = False
game_state = "menu"  # "menu", "play", "gameover"
stars = []
drone_cooldown = 0
drone_angle = 0
last_shop_score = 0
max_enemies = 15
enemy_health_base = 30

healing_stations = []
for _ in range(3):
    hx = random.randint(100, WIDTH - 100)
    hy = random.randint(100, HEIGHT - 100)
    healing_stations.append([hx, hy])

for _ in range(80):
    stars.append([random.randint(0, WIDTH), random.randint(0, HEIGHT), random.randint(1, 3)])


# ---------- Helpers ----------
def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def draw_text(surface, text, x, y, size=28, color=(255, 255, 255), center=False):
    font = pygame.font.SysFont(None, size)
    img = font.render(text, True, color)
    rect = img.get_rect()
    if center:
        rect.center = (x, y)
    else:
        rect.topleft = (x, y)
    surface.blit(img, rect)


def draw_ufo(surface, x, y):
    # Main body
    pygame.draw.ellipse(surface, (180, 240, 255), (int(x) - 25, int(y) - 8, 50, 20))
    # Dome
    pygame.draw.circle(surface, (150, 210, 255), (int(x), int(y) - 10), 15)
    pygame.draw.circle(surface, (100, 100, 250), (int(x), int(y) - 10), 15, 2)
    # Lights
    for lx in [-18, -9, 0, 9, 18]:
        pygame.draw.circle(surface, (255, 255, 80), (int(x + lx), int(y) + 6), 3)


def reset():
    global player, bullets, enemies, enemy_bullets, spikes, pickups
    global bullet_cooldown, enemy_spawn_timer, shop_state, boss_spawned, boss
    global drone_cooldown, last_shop_score, max_enemies, enemy_health_base, healing_stations
    global drone_angle

    player = {
        "x": WIDTH // 2, "y": HEIGHT // 2, "speed": 6,
        "health": 100, "score": 0, "gems": 0,
        "shield": False, "shield_radius": 0, "shield_damage": 0,
        "drones": 0, "drone_damage": 0
    }
    bullets = []
    enemies = []
    enemy_bullets = []
    spikes = []
    pickups = []
    bullet_cooldown = 0
    enemy_spawn_timer = 0
    boss_spawned = False
    boss = None
    shop_state = False
    drone_cooldown = 0
    drone_angle = 0
    last_shop_score = 0
    max_enemies = 15
    enemy_health_base = 30

    healing_stations = []
    for _ in range(3):
        hx = random.randint(100, WIDTH - 100)
        hy = random.randint(100, HEIGHT - 100)
        healing_stations.append([hx, hy])


def handle_shop_key(key):
    global shop_state

    if key == pygame.K_SPACE or key == pygame.K_ESCAPE:
        shop_state = False
        return

    mapping = {
        pygame.K_1: 1, pygame.K_KP1: 1,
        pygame.K_2: 2, pygame.K_KP2: 2,
        pygame.K_3: 3, pygame.K_KP3: 3,
        pygame.K_4: 4, pygame.K_KP4: 4,
        pygame.K_5: 5, pygame.K_KP5: 5,
        pygame.K_6: 6, pygame.K_KP6: 6,
        pygame.K_7: 7, pygame.K_KP7: 7,
        pygame.K_8: 8, pygame.K_KP8: 8,
    }
    choice = mapping.get(key)
    if choice is None:
        return

    if choice == 1 and player["gems"] >= 10:
        player["health"] = min(100, player["health"] + 25)
        player["gems"] -= 10

    elif choice == 2 and player["gems"] >= 20:
        player["speed"] += 1
        player["gems"] -= 20

    elif choice == 3 and player["gems"] >= 15 and not player["shield"]:
        player["shield"] = True
        player["shield_radius"] = 55
        player["shield_damage"] = 20
        player["gems"] -= 15

    elif choice == 4 and player["shield"] and player["gems"] >= 15:
        player["shield_radius"] += 20
        player["gems"] -= 15

    elif choice == 5 and player["shield"] and player["gems"] >= 15:
        player["shield_damage"] += 10
        player["gems"] -= 15

    elif choice == 6 and player["gems"] >= 30 and player["drones"] == 0:
        player["drones"] = 1
        player["drone_damage"] = 10
        player["gems"] -= 30

    elif choice == 7 and player["drones"] > 0 and player["gems"] >= 20:
        player["drones"] += 1
        player["gems"] -= 20

    elif choice == 8 and player["drones"] > 0 and player["gems"] >= 20:
        player["drone_damage"] += 10
        player["gems"] -= 20


def draw_shop(screen):
    # Semi-transparent overlay
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 180))
    screen.blit(overlay, (0, 0))

    # Shop panel
    panel_w, panel_h = 500, 500
    panel_x = WIDTH // 2 - panel_w // 2
    panel_y = HEIGHT // 2 - panel_h // 2
    pygame.draw.rect(screen, (30, 30, 60), (panel_x, panel_y, panel_w, panel_h), border_radius=15)
    pygame.draw.rect(screen, (100, 100, 200), (panel_x, panel_y, panel_w, panel_h), 3, border_radius=15)

    draw_text(screen, "SHOP", WIDTH // 2, panel_y + 30, size=48, color=(255, 215, 0), center=True)
    draw_text(screen, f"Gems: {player['gems']}", WIDTH // 2, panel_y + 70, size=32, color=(0, 255, 200), center=True)

    items = [
        ("1. Heal +25", 10, player["health"] < 100),
        ("2. Speed +1", 20, True),
        ("3. Shield (new)", 15, not player["shield"]),
        ("4. Shield Size +", 15, player["shield"]),
        ("5. Shield Damage +", 15, player["shield"]),
        ("6. Drone (new)", 30, player["drones"] == 0),
        ("7. Extra Drone", 20, player["drones"] > 0),
        ("8. Drone Damage +", 20, player["drones"] > 0),
    ]

    y = panel_y + 110
    for text, cost, available in items:
        can_afford = player["gems"] >= cost and available
        color = (0, 255, 100) if can_afford else (100, 100, 100)
        draw_text(screen, f"{text} ({cost} gems)", WIDTH // 2, y, size=28, color=color, center=True)
        y += 40

    draw_text(screen, "Press number to buy, SPACE to close", WIDTH // 2, panel_y + panel_h - 40, size=24, color=(200, 200, 200), center=True)


async def main():
    global bullet_cooldown, enemy_spawn_timer, game_state, boss, boss_spawned
    global shop_state, drone_cooldown, last_shop_score, max_enemies, enemy_health_base
    global drone_angle

    pygame.init()

    # Browser autoplay/audio unlock helper (harmless on desktop)
    try:
        pygame.mixer.init()
    except Exception:
        pass

    pygame.display.set_caption("Eddie Space Runner")
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    clock = pygame.time.Clock()

    unlocked = False  # require a click or key press first (browser policy)

    running = True
    while running:
        clock.tick(FPS)

        # ---- Events ----
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            # Any user gesture unlocks browser runtime
            if event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                unlocked = True

            if event.type == pygame.KEYDOWN:
                if shop_state:
                    handle_shop_key(event.key)
                    continue

                if game_state == "menu" and event.key == pygame.K_SPACE:
                    reset()
                    game_state = "play"

                elif game_state == "gameover" and event.key == pygame.K_SPACE:
                    reset()
                    game_state = "play"

                elif game_state == "play" and event.key == pygame.K_TAB:
                    shop_state = True

        # ---- Unlock screen ----
        if not unlocked:
            screen.fill((10, 15, 30))
            draw_text(screen, "Click or press any key to start", WIDTH // 2, HEIGHT // 2, size=50, center=True)
            pygame.display.flip()
            await asyncio.sleep(0)  # Pygbag yield
            continue

        keys = pygame.key.get_pressed()

        # ---- Update ----
        if game_state == "play" and not shop_state:
            if player["health"] <= 0:
                player["health"] = 0
                game_state = "gameover"

            # Stars parallax
            for s in stars:
                s[1] += s[2] * 0.8
                if s[1] > HEIGHT:
                    s[0] = random.randint(0, WIDTH)
                    s[1] = 0

            # Player movement
            if keys[pygame.K_LEFT] and player["x"] > 25:
                player["x"] -= player["speed"]
            if keys[pygame.K_RIGHT] and player["x"] < WIDTH - 25:
                player["x"] += player["speed"]
            if keys[pygame.K_UP] and player["y"] > 25:
                player["y"] -= player["speed"]
            if keys[pygame.K_DOWN] and player["y"] < HEIGHT - 25:
                player["y"] += player["speed"]

            # Shooting
            if bullet_cooldown > 0:
                bullet_cooldown -= 1

            if bullet_cooldown == 0:
                if keys[pygame.K_w]:
                    bullets.append([player["x"], player["y"] - 20, 0, -14, None])
                    bullet_cooldown = 8
                elif keys[pygame.K_s]:
                    bullets.append([player["x"], player["y"] + 20, 0, 14, None])
                    bullet_cooldown = 8
                elif keys[pygame.K_a]:
                    bullets.append([player["x"] - 20, player["y"], -14, 0, None])
                    bullet_cooldown = 8
                elif keys[pygame.K_d]:
                    bullets.append([player["x"] + 20, player["y"], 14, 0, None])
                    bullet_cooldown = 8

            # Update bullets
            for b in bullets:
                b[0] += b[2]
                b[1] += b[3]
            bullets[:] = [b for b in bullets if 0 < b[0] < WIDTH and 0 < b[1] < HEIGHT]

            # Healing stations
            for hx, hy in healing_stations:
                if math.hypot(player["x"] - hx, player["y"] - hy) < 45 and player["health"] < 100:
                    player["health"] = min(100, player["health"] + 0.25)

            # Spawn enemies
            enemy_spawn_timer -= 1
            if enemy_spawn_timer <= 0 and len(enemies) < max_enemies:
                # Spawn from edges
                side = random.randint(0, 3)
                if side == 0:  # top
                    ex, ey = random.randint(40, WIDTH - 40), -30
                elif side == 1:  # bottom
                    ex, ey = random.randint(40, WIDTH - 40), HEIGHT + 30
                elif side == 2:  # left
                    ex, ey = -30, random.randint(40, HEIGHT - 40)
                else:  # right
                    ex, ey = WIDTH + 30, random.randint(40, HEIGHT - 40)
                
                shooter = random.random() < 0.15
                enemy_health = enemy_health_base + int(player["score"] * 0.8)
                enemies.append([ex, ey, enemy_health, enemy_health, shooter])
                enemy_spawn_timer = random.randint(25, 50)

            # Move enemies
            for e in enemies:
                ex, ey, eh, emh, shooter = e
                dx = player["x"] - ex
                dy = player["y"] - ey
                dist = math.hypot(dx, dy)
                speed = 1.5 if not shooter else 1.0
                if dist > 0:
                    e[0] += dx / dist * speed
                    e[1] += dy / dist * speed

                # Shooters fire at player
                if shooter and random.random() < 0.01 and dist < 400:
                    bvx = dx / dist * 5
                    bvy = dy / dist * 5
                    enemy_bullets.append([e[0], e[1], bvx, bvy])

            # Update enemy bullets
            for eb in enemy_bullets:
                eb[0] += eb[2]
                eb[1] += eb[3]
            enemy_bullets[:] = [eb for eb in enemy_bullets if 0 < eb[0] < WIDTH and 0 < eb[1] < HEIGHT]

            # Check enemy bullet hits on player
            for eb in enemy_bullets[:]:
                if math.hypot(eb[0] - player["x"], eb[1] - player["y"]) < 20:
                    if player["shield"] and math.hypot(eb[0] - player["x"], eb[1] - player["y"]) < player["shield_radius"]:
                        enemy_bullets.remove(eb)
                    else:
                        player["health"] -= 8
                        enemy_bullets.remove(eb)

            # Check bullet hits on enemies
            for b in bullets[:]:
                bx, by = b[0], b[1]
                drone_type = b[4] if len(b) > 4 else None
                for e in enemies[:]:
                    ex, ey, eh, emh, shooter = e
                    if math.hypot(bx - ex, by - ey) < 25:
                        damage = (15 + player["drone_damage"]) if drone_type == "drone" else 30
                        e[2] -= damage
                        if b in bullets:
                            bullets.remove(b)
                        if e[2] <= 0:
                            # Drop gems
                            for _ in range(random.randint(1, 3)):
                                pickups.append([ex + random.randint(-15, 15), ey + random.randint(-15, 15)])
                            enemies.remove(e)
                            player["score"] += 1
                        break

            # Shield damage to enemies
            if player["shield"]:
                for e in enemies[:]:
                    dist = math.hypot(e[0] - player["x"], e[1] - player["y"])
                    if dist < player["shield_radius"]:
                        e[2] -= player["shield_damage"] * 0.1
                        if e[2] <= 0:
                            for _ in range(random.randint(1, 3)):
                                pickups.append([e[0] + random.randint(-15, 15), e[1] + random.randint(-15, 15)])
                            enemies.remove(e)
                            player["score"] += 1

            # Collect pickups (gems)
            for g in pickups[:]:
                dx = player["x"] - g[0]
                dy = player["y"] - g[1]
                dist = math.hypot(dx, dy)
                if dist < 80:
                    # Attract to player
                    g[0] += dx / dist * 4
                    g[1] += dy / dist * 4
                if dist < 25:
                    player["gems"] += 1
                    pickups.remove(g)

            # Enemy collision with player
            for e in enemies[:]:
                dist = math.hypot(e[0] - player["x"], e[1] - player["y"])
                if dist < 30:
                    if player["shield"]:
                        # Shield blocks and damages enemy
                        e[2] -= player["shield_damage"]
                        # Push enemy back
                        dx = e[0] - player["x"]
                        dy = e[1] - player["y"]
                        if dist > 0:
                            e[0] += dx / dist * 30
                            e[1] += dy / dist * 30
                        if e[2] <= 0:
                            for _ in range(random.randint(1, 3)):
                                pickups.append([e[0], e[1]])
                            enemies.remove(e)
                            player["score"] += 1
                    else:
                        player["health"] -= 15
                        # Push enemy back
                        dx = e[0] - player["x"]
                        dy = e[1] - player["y"]
                        if dist > 0:
                            e[0] += dx / dist * 50
                            e[1] += dy / dist * 50

            # Drone shooting
            if player["drones"] > 0:
                drone_cooldown -= 1
                drone_angle += 0.03
                if drone_cooldown <= 0 and enemies:
                    # Find closest enemy
                    closest = min(enemies, key=lambda e: math.hypot(e[0] - player["x"], e[1] - player["y"]))
                    dx = closest[0] - player["x"]
                    dy = closest[1] - player["y"]
                    dist = math.hypot(dx, dy)
                    if dist > 0 and dist < 400:
                        for i in range(player["drones"]):
                            bullets.append([player["x"], player["y"], dx / dist * 10, dy / dist * 10, "drone"])
                        drone_cooldown = 25

            # Boss spawn
            if player["score"] >= 25 and not boss_spawned:
                boss_spawned = True
                boss = [WIDTH // 2, -80, 500, 500, 0]

            # Boss logic
            if boss:
                bx, by, bh, bmh, timer = boss
                # Move towards center/player
                if by < 120:
                    boss[1] += 2
                else:
                    # Move side to side
                    boss[0] += math.sin(timer * 0.02) * 3
                    boss[4] += 1

                    # Boss attacks
                    if timer % 60 == 0:
                        # Shoot spread
                        for angle in range(-30, 31, 15):
                            rad = math.radians(90 + angle)
                            enemy_bullets.append([boss[0], boss[1] + 40, math.cos(rad) * 6, math.sin(rad) * 6])

                # Check bullet hits on boss
                for b in bullets[:]:
                    if math.hypot(b[0] - boss[0], b[1] - boss[1]) < 60:
                        damage = 15 if b[4] == "drone" else 30
                        boss[2] -= damage
                        bullets.remove(b)

                # Boss defeated
                if boss[2] <= 0:
                    for _ in range(20):
                        pickups.append([boss[0] + random.randint(-50, 50), boss[1] + random.randint(-50, 50)])
                    player["score"] += 50
                    boss = None

            # Increase difficulty
            if player["score"] > 0 and player["score"] % 10 == 0 and player["score"] != last_shop_score:
                max_enemies = min(25, max_enemies + 1)
                enemy_health_base += 5

        # ---- Draw ----
        screen.fill((10, 15, 30))

        # Stars
        for s in stars:
            pygame.draw.circle(screen, (255, 255, 255), (int(s[0]), int(s[1])), int(s[2]))

        # Healing stations
        for hx, hy in healing_stations:
            pygame.draw.circle(screen, (0, 180, 80), (int(hx), int(hy)), 40)
            pygame.draw.circle(screen, (0, 255, 100), (int(hx), int(hy)), 35)
            pygame.draw.circle(screen, (255, 255, 255), (int(hx), int(hy)), 40, 2)
            # Cross
            pygame.draw.rect(screen, (255, 255, 255), (int(hx) - 4, int(hy) - 15, 8, 30))
            pygame.draw.rect(screen, (255, 255, 255), (int(hx) - 15, int(hy) - 4, 30, 8))

        # Pickups (gems)
        for g in pickups:
            pygame.draw.polygon(screen, (0, 255, 200), [
                (g[0], g[1] - 8), (g[0] + 6, g[1]), (g[0], g[1] + 8), (g[0] - 6, g[1])
            ])
            pygame.draw.polygon(screen, (150, 255, 255), [
                (g[0], g[1] - 8), (g[0] + 6, g[1]), (g[0], g[1] + 8), (g[0] - 6, g[1])
            ], 2)

        # Enemies
        for e in enemies:
            ex, ey, eh, emh, shooter = e
            color = (255, 80, 80) if not shooter else (255, 150, 50)
            pygame.draw.circle(screen, color, (int(ex), int(ey)), 20)
            pygame.draw.circle(screen, (255, 255, 255), (int(ex), int(ey)), 20, 2)
            # Health bar
            hw = 30
            pygame.draw.rect(screen, (100, 0, 0), (int(ex) - hw // 2, int(ey) - 30, hw, 5))
            pygame.draw.rect(screen, (0, 255, 0), (int(ex) - hw // 2, int(ey) - 30, int(hw * eh / emh), 5))

        # Boss
        if boss:
            bx, by, bh, bmh, _ = boss
            pygame.draw.circle(screen, (200, 50, 200), (int(bx), int(by)), 60)
            pygame.draw.circle(screen, (255, 100, 255), (int(bx), int(by)), 55)
            pygame.draw.circle(screen, (255, 255, 255), (int(bx), int(by)), 60, 3)
            # Eyes
            pygame.draw.circle(screen, (255, 0, 0), (int(bx) - 20, int(by) - 10), 12)
            pygame.draw.circle(screen, (255, 0, 0), (int(bx) + 20, int(by) - 10), 12)
            # Boss health bar
            pygame.draw.rect(screen, (100, 0, 0), (WIDTH // 2 - 150, HEIGHT - 40, 300, 20))
            pygame.draw.rect(screen, (255, 0, 200), (WIDTH // 2 - 150, HEIGHT - 40, int(300 * bh / bmh), 20))
            pygame.draw.rect(screen, (255, 255, 255), (WIDTH // 2 - 150, HEIGHT - 40, 300, 20), 2)
            draw_text(screen, "BOSS", WIDTH // 2, HEIGHT - 55, size=24, center=True)

        # Enemy bullets
        for eb in enemy_bullets:
            pygame.draw.circle(screen, (255, 100, 100), (int(eb[0]), int(eb[1])), 6)

        # Player shield
        if player["shield"]:
            pygame.draw.circle(screen, (100, 200, 255), (int(player["x"]), int(player["y"])), int(player["shield_radius"]), 3)

        # Player UFO
        draw_ufo(screen, player["x"], player["y"])

        # Drones
        if player["drones"] > 0:
            for i in range(player["drones"]):
                angle = drone_angle + (2 * math.pi * i / player["drones"])
                dx = player["x"] + math.cos(angle) * 50
                dy = player["y"] + math.sin(angle) * 50
                pygame.draw.circle(screen, (100, 255, 255), (int(dx), int(dy)), 10)
                pygame.draw.circle(screen, (255, 255, 255), (int(dx), int(dy)), 10, 2)

        # Bullets
        for b in bullets:
            color = (100, 255, 255) if b[4] == "drone" else (255, 255, 100)
            pygame.draw.circle(screen, color, (int(b[0]), int(b[1])), 5)

        # HUD
        pygame.draw.rect(screen, (50, 50, 50), pygame.Rect(WIDTH // 2 - 150, 10, 300, 25), border_radius=5)
        health_width = int(300 * max(0, player["health"]) / 100)
        health_color = (0, 255, 60) if player["health"] > 30 else (255, 100, 0)
        pygame.draw.rect(screen, health_color, pygame.Rect(WIDTH // 2 - 150, 10, health_width, 25), border_radius=5)
        pygame.draw.rect(screen, (250, 250, 250), pygame.Rect(WIDTH // 2 - 150, 10, 300, 25), 2, border_radius=5)
        draw_text(screen, f"{int(player['health'])}%", WIDTH // 2, 14, size=22, color=(255, 255, 255), center=True)

        draw_text(screen, f"Score: {player['score']}", 15, 10, size=28)
        draw_text(screen, f"Gems: {player['gems']}", 15, 40, size=28, color=(0, 255, 200))
        draw_text(screen, "TAB: Shop", WIDTH - 120, 10, size=24, color=(200, 200, 200))

        # Menu screen
        if game_state == "menu":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((10, 15, 30, 220))
            screen.blit(overlay, (0, 0))
            
            draw_text(screen, "EDDIE SPACE RUNNER", WIDTH // 2, 150, size=72, color=(100, 200, 255), center=True)
            draw_text(screen, "Move: Arrow Keys", WIDTH // 2, 280, size=36, color=(255, 255, 0), center=True)
            draw_text(screen, "Shoot: W/A/S/D", WIDTH // 2, 330, size=36, color=(0, 255, 255), center=True)
            draw_text(screen, "Shop: TAB", WIDTH // 2, 380, size=36, color=(0, 255, 200), center=True)
            draw_text(screen, "Stand on green circles to heal!", WIDTH // 2, 440, size=32, color=(0, 255, 100), center=True)
            draw_text(screen, "Press SPACE to Start", WIDTH // 2, 520, size=48, color=(255, 255, 255), center=True)

        # Game over screen
        elif game_state == "gameover":
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            screen.blit(overlay, (0, 0))
            
            draw_text(screen, "GAME OVER", WIDTH // 2, HEIGHT // 2 - 80, size=80, color=(255, 50, 50), center=True)
            draw_text(screen, f"Final Score: {player['score']}", WIDTH // 2, HEIGHT // 2, size=48, color=(255, 255, 255), center=True)
            draw_text(screen, f"Gems Collected: {player['gems']}", WIDTH // 2, HEIGHT // 2 + 50, size=36, color=(0, 255, 200), center=True)
            draw_text(screen, "Press SPACE to Play Again", WIDTH // 2, HEIGHT // 2 + 120, size=36, center=True)

        # Shop overlay
        if shop_state:
            draw_shop(screen)

        pygame.display.flip()
        await asyncio.sleep(0)  # Pygbag yield - REQUIRED for browser

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    asyncio.run(main())
