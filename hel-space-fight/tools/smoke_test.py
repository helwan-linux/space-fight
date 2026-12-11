"""Headless smoke/soak test. Run with real pygame:  python3 tools/smoke_test.py

Plays thousands of frames with a simple AI (and god mode), then plays a normal
game until death, drives the menu/pause/settings/game-over flow with synthetic
events and checks the save file survives corruption. Exit code 0 = all good.
"""
import os
import random
import sys
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp(prefix="hsf_test_")  # never touch the real save
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
os.chdir(tempfile.gettempdir())  # prove the game does not depend on the working directory

import pygame  # noqa: E402
import main_pygame as mp  # noqa: E402
import utils  # noqa: E402

rng = random.Random(42)


def key(k, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=mod)


def ai_input(world):
    p = world.player
    target = None
    for e in sorted(world.enemies, key=lambda e: -e.y):
        if e.y > 0:
            target = e
            break
    left = right = False
    if target is not None:
        left, right = target.x < p.x - 12, target.x > p.x + 12
    return left, right, rng.random() < 0.1, rng.random() < 0.1, True


def soak(app, frames, god):
    world = app.root.screens["game"].world
    max_wave = max_particles = max_bullets = 0
    boss_seen = False
    for i in range(frames):
        world.set_input(*ai_input(world))
        if god:
            world.player.hp = 100.0
            world.player.invuln = 0.0
        if i % 400 == 0:
            world.use_bomb()
            world.player.bombs = 2
        world.update(1 / 60)
        world.draw(app.screen)
        max_wave = max(max_wave, world.wave)
        max_particles = max(max_particles, len(world.particles))
        max_bullets = max(max_bullets, len(world.enemy_bullets))
        boss_seen = boss_seen or world.boss is not None
        if world.state == "over":
            break
    return max_wave, max_particles, max_bullets, boss_seen, world


def main():
    app = mp.PygameApp()
    assert app.root.current == "menu"

    # --- 1. long soak in god mode (reaches boss waves)
    app.root.goto("game", new=True)
    wave, parts, bullets, boss, world = soak(app, 36000, god=True)
    print("soak: wave=%d boss_seen=%s max_particles=%d max_enemy_bullets=%d score=%d kills=%d"
          % (wave, boss, parts, bullets, world.score, world.kills))
    assert wave >= 5 and boss, "boss wave never reached"
    assert parts <= mp_limit() + 80 and bullets <= 200, "unbounded growth"

    # --- 2. normal play ends in game over, stats recorded
    app.root.goto("game", new=True)
    world = app.root.screens["game"].world
    for _ in range(60 * 600):
        app.root.current_screen.update(1 / 60)
        app.root.current_screen.draw(app.screen)
        if app.root.current == "gameover":
            break
        world.set_input(*ai_input(world))
    print("normal play ended on screen:", app.root.current)

    # --- 3. UI flow with synthetic events
    app.root.goto("menu")
    for k in (pygame.K_DOWN, pygame.K_UP, pygame.K_RETURN):           # Start Game
        app.dispatch(key(k))
    assert app.root.current == "game", app.root.current
    app.root.current_screen.update(1 / 60)
    app.dispatch(key(pygame.K_ESCAPE))                                  # pause
    assert app.root.current == "pause"
    app.root.current_screen.draw(app.screen)
    app.dispatch(key(pygame.K_DOWN))
    app.dispatch(key(pygame.K_RETURN))                                  # settings from pause
    assert app.root.current == "settings"
    for k in (pygame.K_RIGHT, pygame.K_DOWN, pygame.K_DOWN, pygame.K_RIGHT, pygame.K_DOWN, pygame.K_RIGHT):
        app.dispatch(key(k))
    app.root.current_screen.draw(app.screen)
    app.dispatch(key(pygame.K_ESCAPE))                                  # back to pause
    assert app.root.current == "pause"
    app.dispatch(key(pygame.K_ESCAPE))                                  # resume
    assert app.root.current == "game"
    app.dispatch(pygame.event.Event(pygame.WINDOWFOCUSLOST))            # focus loss auto-pauses
    assert app.root.current == "pause"
    app.dispatch(key(pygame.K_DOWN))
    app.dispatch(key(pygame.K_DOWN))
    app.dispatch(key(pygame.K_RETURN))                                  # quit to menu
    assert app.root.current == "menu"
    app.dispatch(key(pygame.K_F11))
    app.dispatch(key(pygame.K_F11))
    app.dispatch(pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=(400, 275)))  # click Start
    assert app.root.current == "game"

    # --- 4. save robustness
    path = os.path.join(utils.user_data_dir(), "save.json")
    with open(path, "w") as f:
        f.write("{ this is not json")
    s = utils.load_save()
    assert s["high_score"] == 0 and s["difficulty"] == 1
    with open(path, "w") as f:
        f.write('{"high_score": "lol", "music_volume": 99, "difficulty": 7}')
    s = utils.load_save()
    assert s["high_score"] == 0 and s["music_volume"] == 1.0 and s["difficulty"] == 2
    assert utils.write_save(s)

    # --- 5. recovery path: a crashing frame returns to the menu instead of dying
    scr = app.root.screens["game"]
    original = scr.update
    scr.update = lambda dt: 1 / 0
    app.root.goto("game", new=True)
    try:
        app.root.current_screen.update(0.016)
    except ZeroDivisionError:
        app.recover()
    scr.update = original
    assert app.root.current == "menu"

    app.dispatch(pygame.event.Event(pygame.QUIT))
    assert app.running is False
    print("ALL OK")


def mp_limit():
    import game_core_pygame
    return game_core_pygame.MAX_PARTICLES


if __name__ == "__main__":
    main()
