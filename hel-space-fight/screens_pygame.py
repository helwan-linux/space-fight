# screens_pygame.py - menu, settings, game, pause and game-over screens.
import math

import pygame

from game_core_pygame import DIFFICULTY, Backdrop, GameWorld
from utils import HEIGHT, WIDTH, clamp

ACTIVATE_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
STRICT_ACTIVATE_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)


# ------------------------------------------------------------------------- UI
class MenuItem:
    def __init__(self, label, kind="button", action=None, value=0.0, options=None, index=0, on_change=None):
        self.label = label
        self.kind = kind            # "button" | "slider" | "choice"
        self.action = action
        self.value = value
        self.options = options or []
        self.index = index
        self.on_change = on_change


class MenuList:
    """Vertical menu usable with keyboard (arrows/WASD/Enter) and mouse."""

    def __init__(self, assets, items, cx, top, width=340, height=50, gap=12, activate_keys=ACTIVATE_KEYS):
        self.assets = assets
        self.items = items
        self.sel = 0
        self.drag = None
        self.activate_keys = activate_keys
        self.rects = [pygame.Rect(cx - width // 2, top + i * (height + gap), width, height) for i in range(len(items))]

    def _track(self, i):
        r = self.rects[i]
        return pygame.Rect(r.x + int(r.width * 0.46), r.centery - 4, int(r.width * 0.5), 8)

    def _set_slider_from_x(self, i, x):
        t = self._track(i)
        item = self.items[i]
        item.value = clamp((x - t.x) / float(t.width), 0.0, 1.0)
        if item.on_change:
            item.on_change(item.value)

    def _adjust(self, direction):
        item = self.items[self.sel]
        if item.kind == "slider":
            item.value = clamp(item.value + 0.05 * direction, 0.0, 1.0)
            if item.on_change:
                item.on_change(item.value)
            self.assets.play("click.wav", 0.4, gap=0.05)
        elif item.kind == "choice" and item.options:
            item.index = (item.index + direction) % len(item.options)
            if item.on_change:
                item.on_change(item.index)
            self.assets.play("click.wav", 0.6, gap=0.05)

    def _activate(self):
        item = self.items[self.sel]
        self.assets.play("click.wav", 0.7, gap=0.05)
        if item.kind == "button" and item.action:
            item.action()
        elif item.kind == "choice":
            self._adjust(1)

    def handle_event(self, event):
        n = len(self.items)
        if event.type == pygame.KEYDOWN:
            k = event.key
            if k in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % n
                self.assets.play("click.wav", 0.4, gap=0.05)
                return True
            if k in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % n
                self.assets.play("click.wav", 0.4, gap=0.05)
                return True
            if k in (pygame.K_LEFT, pygame.K_a):
                self._adjust(-1)
                return True
            if k in (pygame.K_RIGHT, pygame.K_d):
                self._adjust(1)
                return True
            if k in self.activate_keys:
                self._activate()
                return True
        elif event.type == pygame.MOUSEMOTION:
            if self.drag is not None:
                self._set_slider_from_x(self.drag, event.pos[0])
                return True
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos) and self.sel != i:
                    self.sel = i
                    break
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, r in enumerate(self.rects):
                if r.collidepoint(event.pos):
                    self.sel = i
                    item = self.items[i]
                    if item.kind == "slider":
                        self.drag = i
                        self._set_slider_from_x(i, event.pos[0])
                    else:
                        self._activate()
                    return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.drag is not None:
                self.drag = None
                return True
        return False

    def draw(self, screen, t):
        a = self.assets
        for i, (item, r) in enumerate(zip(self.items, self.rects)):
            sel = i == self.sel
            pulse = 0.5 + 0.5 * math.sin(t * 5) if sel else 0.0
            fill = (26, 60, 120) if sel else (14, 22, 44)
            border = (int(90 + 80 * pulse), int(170 + 60 * pulse), 255) if sel else (50, 72, 112)
            pygame.draw.rect(screen, fill, r, border_radius=10)
            pygame.draw.rect(screen, border, r, 2, border_radius=10)
            col = (255, 255, 255) if sel else (190, 205, 235)
            if item.kind == "button":
                s = a.text(item.label, 34, col)
                screen.blit(s, s.get_rect(center=r.center))
            else:
                screen.blit(a.text(item.label, 28, col), (r.x + 16, r.centery - 11))
                if item.kind == "slider":
                    tr = self._track(i)
                    pygame.draw.rect(screen, (40, 52, 84), tr, border_radius=4)
                    pygame.draw.rect(screen, (70, 170, 255), (tr.x, tr.y, int(tr.width * item.value), tr.height), border_radius=4)
                    pygame.draw.circle(screen, (255, 255, 255), (tr.x + int(tr.width * item.value), tr.centery), 9)
                else:
                    txt = a.text("< %s >" % item.options[item.index], 28, (120, 215, 255) if sel else (150, 180, 220))
                    screen.blit(txt, (r.right - 16 - txt.get_width(), r.centery - 11))


# -------------------------------------------------------------------- screens
class Screen:
    name = "screen"

    def __init__(self, app):
        self.app = app
        self.assets = app.assets
        self.t = 0.0

    def on_enter(self, **kw):
        self.t = 0.0

    def on_leave(self):
        pass

    def on_focus_lost(self):
        pass

    def handle_event(self, event):
        pass

    def update(self, dt):
        self.t += dt

    def draw(self, screen):
        screen.fill((0, 0, 0))


def draw_title(screen, assets, t, y=110):
    a = assets
    main = a.text("HEL SPACE FIGHT", 96, (120, 210, 255))
    glow = a.glow(160, (30, 80, 160))
    bob = math.sin(t * 1.6) * 4
    screen.blit(glow, (WIDTH // 2 - 160, int(y + bob) - 130), special_flags=pygame.BLEND_RGB_ADD)
    screen.blit(main, main.get_rect(center=(WIDTH // 2, int(y + bob))))
    sub = a.text("D E F E N D   T H E   G A L A X Y", 26, (255, 200, 110))
    screen.blit(sub, sub.get_rect(center=(WIDTH // 2, int(y + 52 + bob))))


class MainMenuScreen(Screen):
    name = "menu"

    def __init__(self, app):
        super().__init__(app)
        self.backdrop = Backdrop(self.assets, speed=22, seed=3)
        self.ship = self.assets.fit("player.png", w=96)
        items = [
            MenuItem("Start Game", action=lambda: app.root.goto("game", new=True)),
            MenuItem("Settings", action=lambda: app.root.goto("settings", back="menu")),
            MenuItem("Exit", action=lambda: pygame.event.post(pygame.event.Event(pygame.QUIT))),
        ]
        self.menu = MenuList(self.assets, items, WIDTH // 2, 250)

    def on_enter(self, **kw):
        super().on_enter()
        self.assets.start_music()
        self.assets.duck_music(1.0)

    def handle_event(self, event):
        self.menu.handle_event(event)

    def update(self, dt):
        super().update(dt)
        self.backdrop.update(dt)

    def draw(self, screen):
        self.backdrop.draw(screen)
        draw_title(screen, self.assets, self.t)
        self.menu.draw(screen, self.t)
        a = self.assets
        # hovering ship decoration
        sy = 470 + math.sin(self.t * 2.0) * 8
        screen.blit(self.ship, self.ship.get_rect(center=(WIDTH // 2, int(sy))))
        hi = a.text("BEST SCORE  %d     BEST WAVE  %d" % (self.app.save["high_score"], self.app.save["best_wave"]), 24, (255, 220, 120))
        screen.blit(hi, hi.get_rect(center=(WIDTH // 2, 548)))
        hint = a.text("Arrows / WASD move  -  Space or Mouse fire  -  B bomb  -  P / Esc pause  -  F11 fullscreen", 19, (150, 165, 200))
        screen.blit(hint, hint.get_rect(center=(WIDTH // 2, 578)))


class SettingsScreen(Screen):
    name = "settings"

    def __init__(self, app):
        super().__init__(app)
        self.backdrop = Backdrop(self.assets, speed=22, seed=3)
        self.back = "menu"
        s = app.save
        self.items = [
            MenuItem("Music", "slider", value=s["music_volume"], on_change=self._music),
            MenuItem("Sound FX", "slider", value=s["sfx_volume"], on_change=self._sfx),
            MenuItem("Difficulty", "choice", options=[d["name"] for d in DIFFICULTY], index=s["difficulty"], on_change=self._difficulty),
            MenuItem("Screen Shake", "choice", options=["On", "Off"], index=0 if s["screen_shake"] else 1, on_change=self._shake),
            MenuItem("Fullscreen", "choice", options=["Off", "On"], index=1 if s["fullscreen"] else 0, on_change=self._fullscreen),
            MenuItem("Back", action=self.go_back),
        ]
        self.menu = MenuList(self.assets, self.items, WIDTH // 2, 170, width=480, height=50, gap=12)

    def on_enter(self, back="menu", **kw):
        super().on_enter()
        self.back = back
        s = self.app.save
        self.items[4].index = 1 if s["fullscreen"] else 0  # may have changed via F11

    def _music(self, v):
        self.app.save["music_volume"] = v
        self.assets.set_volumes(music=v)

    def _sfx(self, v):
        self.app.save["sfx_volume"] = v
        self.assets.set_volumes(sfx=v)

    def _difficulty(self, i):
        self.app.save["difficulty"] = i

    def _shake(self, i):
        self.app.save["screen_shake"] = (i == 0)

    def _fullscreen(self, i):
        self.app.set_fullscreen(i == 1)

    def go_back(self):
        self.app.save_game_data()
        self.app.root.goto(self.back, resume=True)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.go_back()
            return
        self.menu.handle_event(event)

    def update(self, dt):
        super().update(dt)
        self.backdrop.update(dt)
        self.items[4].index = 1 if self.app.fullscreen else 0  # stays in sync with F11

    def draw(self, screen):
        self.backdrop.draw(screen)
        t = self.assets.text("SETTINGS", 64, (120, 210, 255))
        screen.blit(t, t.get_rect(center=(WIDTH // 2, 100)))
        self.menu.draw(screen, self.t)
        note = self.assets.text("Difficulty applies to the next game", 20, (150, 165, 200))
        screen.blit(note, note.get_rect(center=(WIDTH // 2, 556)))


class GameScreen(Screen):
    name = "game"

    def __init__(self, app):
        super().__init__(app)
        self.world = GameWorld(app)
        self.mouse_armed = False

    def on_enter(self, new=False, **kw):
        super().on_enter()
        if new:
            self.world.reset()
        self.mouse_armed = False  # a held mouse button from a menu click must not auto-fire
        self.assets.start_music()
        self.assets.duck_music(1.0)

    def pause(self):
        if self.world.state == "playing":
            self.world.set_input(False, False, False, False, False)
            snap = pygame.display.get_surface().copy()
            self.app.root.goto("pause", snapshot=snap)

    def on_focus_lost(self):
        self.pause()

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_ESCAPE, pygame.K_p):
                self.pause()
            elif event.key in (pygame.K_b, pygame.K_x, pygame.K_LSHIFT, pygame.K_RSHIFT):
                self.world.use_bomb()

    def update(self, dt):
        super().update(dt)
        w = self.world
        keys = pygame.key.get_pressed()
        mouse = pygame.mouse.get_pressed()
        if not mouse[0]:
            self.mouse_armed = True
        fire = keys[pygame.K_SPACE] or keys[pygame.K_z] or (self.mouse_armed and mouse[0])
        w.set_input(keys[pygame.K_LEFT] or keys[pygame.K_a], keys[pygame.K_RIGHT] or keys[pygame.K_d],
                    keys[pygame.K_UP] or keys[pygame.K_w], keys[pygame.K_DOWN] or keys[pygame.K_s], bool(fire))
        w.update(dt)
        if w.finished:
            w.finished = False
            stats = w.stats()
            new_best = self.app.record_run(stats)
            self.app.root.goto("gameover", stats=stats, new_best=new_best, snapshot=None)

    def draw(self, screen):
        self.world.draw(screen)


class OverlayScreen(Screen):
    """Screen drawn on top of a frozen frame."""

    def __init__(self, app):
        super().__init__(app)
        self.snapshot = None
        self.dim = pygame.Surface((WIDTH, HEIGHT))
        self.dim.fill((0, 0, 10))
        self.dim.set_alpha(165)

    def draw_base(self, screen):
        if self.snapshot is not None:
            screen.blit(self.snapshot, (0, 0))
        else:
            screen.fill((0, 0, 0))
        screen.blit(self.dim, (0, 0))


class PauseScreen(OverlayScreen):
    name = "pause"

    def __init__(self, app):
        super().__init__(app)
        items = [
            MenuItem("Resume", action=self.resume),
            MenuItem("Settings", action=lambda: app.root.goto("settings", back="pause")),
            MenuItem("Quit to Menu", action=self.quit_to_menu),
        ]
        self.menu = MenuList(self.assets, items, WIDTH // 2, 250)

    def on_enter(self, snapshot=None, resume=False, **kw):
        super().on_enter()
        if snapshot is not None:
            self.snapshot = snapshot
        self.menu.sel = 0
        self.assets.duck_music(0.35)

    def on_leave(self):
        self.assets.duck_music(1.0)

    def resume(self):
        self.app.root.goto("game", new=False)

    def quit_to_menu(self):
        stats = self.app.root.screens["game"].world.stats()
        if stats["score"] > 0:
            self.app.record_run(stats)
        self.app.root.goto("menu")

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_p):
            self.resume()
            return
        self.menu.handle_event(event)

    def draw(self, screen):
        self.draw_base(screen)
        t = self.assets.text("PAUSED", 80, (255, 255, 255))
        screen.blit(t, t.get_rect(center=(WIDTH // 2, 150)))
        self.menu.draw(screen, self.t)


class GameOverScreen(OverlayScreen):
    name = "gameover"

    def __init__(self, app):
        super().__init__(app)
        items = [
            MenuItem("Play Again", action=lambda: app.root.goto("game", new=True)),
            MenuItem("Main Menu", action=lambda: app.root.goto("menu")),
        ]
        # Space is the fire key, so only Enter activates here (no accidental restarts)
        self.menu = MenuList(self.assets, items, WIDTH // 2, 440, width=300, activate_keys=STRICT_ACTIVATE_KEYS)
        self.stats = {}
        self.new_best = False
        self.lock = 0.0

    def on_enter(self, stats=None, new_best=False, snapshot=None, **kw):
        super().on_enter()
        self.stats = stats or {}
        self.new_best = new_best
        self.lock = 0.8
        self.snapshot = pygame.display.get_surface().copy()
        self.menu.sel = 0
        self.assets.duck_music(0.5)

    def on_leave(self):
        self.assets.duck_music(1.0)

    def handle_event(self, event):
        if self.lock > 0 and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.app.root.goto("menu")
            return
        self.menu.handle_event(event)

    def update(self, dt):
        super().update(dt)
        self.lock = max(0.0, self.lock - dt)

    def draw(self, screen):
        self.draw_base(screen)
        a = self.assets
        s = self.stats
        title = a.text("GAME OVER", 88, (255, 80, 70))
        screen.blit(title, title.get_rect(center=(WIDTH // 2, 100)))
        if self.new_best:
            col = (255, 220, 90) if int(self.t * 3) % 2 == 0 else (255, 255, 255)
            nb = a.text("NEW HIGH SCORE!", 44, col)
            screen.blit(nb, nb.get_rect(center=(WIDTH // 2, 165)))
        rows = [("Score", "%d" % s.get("score", 0)),
                ("Wave reached", "%d" % s.get("wave", 1)),
                ("Enemies destroyed", "%d" % s.get("kills", 0)),
                ("Accuracy", "%d%%" % int(s.get("accuracy", 0))),
                ("Best combo", "%d" % s.get("max_combo", 0)),
                ("Time", "%d:%02d" % divmod(int(s.get("time", 0)), 60))]
        y = 215
        for label, val in rows:
            screen.blit(a.text(label, 30, (170, 190, 230)), (WIDTH // 2 - 190, y))
            v = a.text(val, 30, (255, 255, 255))
            screen.blit(v, (WIDTH // 2 + 190 - v.get_width(), y))
            y += 36
        self.menu.draw(screen, self.t)


# -------------------------------------------------------------------- manager
class ScreenManager:
    def __init__(self, app):
        self.app = app
        self.screens = {}
        self._current = None
        for cls in (MainMenuScreen, SettingsScreen, GameScreen, PauseScreen, GameOverScreen):
            self.screens[cls.name] = cls(app)

    @property
    def current(self):
        return self._current.name if self._current else None

    @property
    def current_screen(self):
        return self._current

    def goto(self, name, **kw):
        if name not in self.screens:
            return
        if self._current is not None:
            self._current.on_leave()
        self._current = self.screens[name]
        self._current.on_enter(**kw)
