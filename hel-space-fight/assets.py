# assets.py - cached images, sounds, fonts and small procedural graphics.
# Nothing here is allowed to crash the game: every failure falls back safely.
import time

import pygame

from utils import clamp, get_asset_path, log_error


class Assets:
    def __init__(self):
        self._raw = {}
        self._img = {}
        self._snd = {}
        self._flash = {}
        self._glow = {}
        self._fonts = {}
        self._text = {}
        self._icons = {}
        self._last_play = {}
        self.audio = bool(pygame.mixer.get_init())
        self.sfx_volume = 0.7
        self.music_volume = 0.6
        self.music_duck = 1.0
        self._music_loaded = None
        self._music_state = "stopped"

    # ------------------------------------------------------------------ images
    def _raw_image(self, name):
        if name in self._raw:
            return self._raw[name]
        try:
            img = pygame.image.load(get_asset_path(name)).convert_alpha()
        except Exception as exc:
            log_error("Missing/bad image %s: %s" % (name, exc))
            img = pygame.Surface((64, 64), pygame.SRCALPHA)
            pygame.draw.rect(img, (200, 60, 200, 200), img.get_rect(), border_radius=8)
            pygame.draw.line(img, (255, 255, 255), (8, 8), (56, 56), 3)
            pygame.draw.line(img, (255, 255, 255), (56, 8), (8, 56), 3)
        self._raw[name] = img
        return img

    def fit(self, name, w=None, h=None, flip_y=False):
        """Scaled copy keeping aspect ratio (give w, h, or both)."""
        raw = self._raw_image(name)
        rw, rh = raw.get_size()
        if w and h:
            size = (int(w), int(h))
        elif w:
            size = (int(w), max(1, round(rh * w / rw)))
        elif h:
            size = (max(1, round(rw * h / rh)), int(h))
        else:
            size = (rw, rh)
        key = (name, size, flip_y)
        img = self._img.get(key)
        if img is None:
            img = raw
            if flip_y:
                img = pygame.transform.flip(img, False, True)
            if size != (rw, rh):
                img = pygame.transform.smoothscale(img, size)
            self._img[key] = img
        return img

    def flash(self, img):
        """White-tinted copy used for hit flashes."""
        entry = self._flash.get(id(img))
        if entry is None:
            f = img.copy()
            f.fill((120, 120, 120), special_flags=pygame.BLEND_RGB_ADD)
            entry = (img, f)  # keep img referenced so id() stays unique
            self._flash[id(img)] = entry
        return entry[1]

    def glow(self, radius, color):
        """Soft additive glow (blit with BLEND_RGB_ADD)."""
        key = (radius, color)
        s = self._glow.get(key)
        if s is None:
            s = pygame.Surface((radius * 2, radius * 2))
            s.fill((0, 0, 0))
            for r in range(radius, 0, -2):
                t = 1.0 - r / radius
                f = t * t * 0.95
                pygame.draw.circle(s, (int(color[0] * f), int(color[1] * f), int(color[2] * f)), (radius, radius), r)
            self._glow[key] = s
        return s

    def powerup_icon(self, kind, color):
        s = self._icons.get(kind)
        if s is not None:
            return s
        if kind == "rapid":
            s = self.fit("powerup.png", w=40)
        else:
            s = pygame.Surface((40, 40), pygame.SRCALPHA)
            dark = (int(color[0] * 0.45), int(color[1] * 0.45), int(color[2] * 0.45))
            pygame.draw.circle(s, dark, (20, 20), 19)
            pygame.draw.circle(s, color, (20, 20), 16)
            pygame.draw.circle(s, (255, 255, 255), (14, 13), 5)
            pygame.draw.circle(s, (240, 245, 255), (20, 20), 19, 2)
            if kind == "repair":
                heart = self.fit("heart.png", w=22)
                s.blit(heart, heart.get_rect(center=(20, 21)))
            else:
                letter = {"triple": "T", "shield": "S", "bomb": "B"}.get(kind, "?")
                t = self.font(26).render(letter, True, (20, 20, 30))
                s.blit(t, t.get_rect(center=(20, 21)))
        self._icons[kind] = s
        return s

    # -------------------------------------------------------------------- text
    def font(self, size):
        f = self._fonts.get(size)
        if f is None:
            f = pygame.font.Font(None, size)
            self._fonts[size] = f
        return f

    def text(self, s, size, color=(255, 255, 255), shadow=True):
        key = (s, size, color, shadow)
        surf = self._text.get(key)
        if surf is None:
            if len(self._text) > 400:
                self._text.clear()
            main = self.font(size).render(s, True, color)
            if shadow:
                sh = self.font(size).render(s, True, (0, 0, 0))
                surf = pygame.Surface((main.get_width() + 2, main.get_height() + 2), pygame.SRCALPHA)
                surf.blit(sh, (2, 2))
                surf.blit(main, (0, 0))
            else:
                surf = main
            self._text[key] = surf
        return surf

    # ------------------------------------------------------------------- audio
    def sound(self, name):
        if not self.audio:
            return None
        if name in self._snd:
            return self._snd[name]
        snd = None
        try:
            snd = pygame.mixer.Sound(get_asset_path(name))
        except Exception as exc:
            log_error("Could not load sound %s: %s" % (name, exc))
        self._snd[name] = snd
        return snd

    def play(self, name, volume=1.0, gap=0.0):
        snd = self.sound(name)
        if snd is None:
            return
        now = time.monotonic()
        if gap and now - self._last_play.get(name, 0.0) < gap:
            return
        self._last_play[name] = now
        try:
            snd.set_volume(clamp(volume * self.sfx_volume, 0.0, 1.0))
            snd.play()
        except Exception:
            pass

    def start_music(self, name="music.wav"):
        if not self.audio:
            return
        try:
            if self._music_loaded != name:
                pygame.mixer.music.load(get_asset_path(name))
                self._music_loaded = name
                self._music_state = "stopped"
            if self._music_state == "stopped":
                pygame.mixer.music.play(-1)
            elif self._music_state == "paused":
                pygame.mixer.music.unpause()
            self._music_state = "playing"
            self._apply_music_volume()
        except Exception as exc:
            log_error("Music error: %s" % exc)

    def stop_music(self):
        if not self.audio:
            return
        try:
            pygame.mixer.music.stop()
        except Exception:
            pass
        self._music_state = "stopped"

    def set_volumes(self, music=None, sfx=None):
        if music is not None:
            self.music_volume = clamp(music, 0.0, 1.0)
            self._apply_music_volume()
        if sfx is not None:
            self.sfx_volume = clamp(sfx, 0.0, 1.0)

    def duck_music(self, factor):
        self.music_duck = factor
        self._apply_music_volume()

    def _apply_music_volume(self):
        if not self.audio:
            return
        try:
            pygame.mixer.music.set_volume(clamp(self.music_volume * self.music_duck, 0.0, 1.0))
        except Exception:
            pass
