#!/usr/bin/env python3
# main_pygame.py - entry point of Hel Space Fight (requires pygame >= 2.0)
import os
import sys

# Works from any working directory (installed under /usr/share, double-click, etc.)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pygame  # noqa: E402

from assets import Assets  # noqa: E402
from screens_pygame import ScreenManager  # noqa: E402
from utils import (FPS, HEIGHT, WIDTH, get_asset_path, load_save, log_error,  # noqa: E402
                   log_exception, write_save)

FOCUS_LOST = getattr(pygame, "WINDOWFOCUSLOST", None)


class PygameApp:
    def __init__(self):
        try:
            pygame.mixer.pre_init(44100, -16, 2, 512)
        except Exception:
            pass
        pygame.init()
        if pygame.mixer.get_init():
            try:
                pygame.mixer.set_num_channels(32)
            except Exception:
                pass
        else:
            log_error("Audio device unavailable - running without sound.")

        self.save = load_save()
        self.screen_width, self.screen_height = WIDTH, HEIGHT
        self.fullscreen = False
        self.running = True
        self.clock = pygame.time.Clock()

        pygame.display.set_caption("Hel Space Fight")
        try:
            pygame.display.set_icon(pygame.image.load(get_asset_path("icon.png")))
        except Exception:
            pass
        self.screen = self._open_display(self.save["fullscreen"])

        self.assets = Assets()
        self.assets.set_volumes(music=self.save["music_volume"], sfx=self.save["sfx_volume"])
        self.root = ScreenManager(self)
        self.root.goto("menu")

    # ---------------------------------------------------------------- display
    def _open_display(self, fullscreen):
        flags = pygame.SCALED | pygame.RESIZABLE
        attempts = [flags | pygame.FULLSCREEN, flags, 0] if fullscreen else [flags, 0]
        for fl in attempts:
            try:
                surf = pygame.display.set_mode((WIDTH, HEIGHT), fl)
                self.fullscreen = bool(fl & pygame.FULLSCREEN)
                return surf
            except Exception:
                log_exception("set_mode failed with flags %s" % fl)
        raise RuntimeError("Could not open a window")

    def set_fullscreen(self, on):
        on = bool(on)
        if on != self.fullscreen:
            try:
                pygame.display.toggle_fullscreen()
                self.fullscreen = on
            except Exception:
                log_exception("toggle_fullscreen failed")
        self.save["fullscreen"] = self.fullscreen

    # ------------------------------------------------------------------- data
    def save_game_data(self):
        return write_save(self.save)

    def record_run(self, stats):
        s = self.save
        new_best = stats["score"] > s["high_score"]
        if new_best:
            s["high_score"] = int(stats["score"])
        s["best_wave"] = max(s["best_wave"], int(stats["wave"]))
        s["games_played"] += 1
        self.save_game_data()
        return new_best

    # ------------------------------------------------------------------- loop
    def dispatch(self, event):
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_F11 or (event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and event.mod & pygame.KMOD_ALT):
                self.set_fullscreen(not self.fullscreen)
                return
        if FOCUS_LOST is not None and event.type == FOCUS_LOST:
            self.root.current_screen.on_focus_lost()
            return
        self.root.current_screen.handle_event(event)

    def recover(self):
        """After a frame error: drop the current run and return to the menu."""
        try:
            self.root.screens["game"].world.reset()
        except Exception:
            log_exception("world reset failed during recovery")
        try:
            self.root.goto("menu")
        except Exception:
            log_exception("could not return to menu")

    def run(self):
        failures = 0
        try:
            while self.running:
                dt = min(self.clock.tick(FPS) / 1000.0, 0.05)  # clamp: window drags/hiccups can't teleport things
                try:
                    for event in pygame.event.get():
                        self.dispatch(event)
                    screen = self.root.current_screen
                    screen.update(dt)
                    screen.draw(self.screen)
                    failures = 0
                except Exception:
                    log_exception("Frame error on screen '%s'" % self.root.current)
                    failures += 1
                    if failures >= 5:
                        log_error("Too many consecutive errors - exiting cleanly.")
                        break
                    self.recover()
                pygame.display.flip()
        finally:
            try:
                self.save_game_data()
            finally:
                pygame.quit()


def main():
    try:
        PygameApp().run()
    except Exception:
        log_exception("Fatal error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
