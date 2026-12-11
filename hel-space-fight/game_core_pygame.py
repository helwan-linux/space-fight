# game_core_pygame.py - the game world: waves, collisions, scoring, effects, HUD.
import math
import random

import pygame

from entities_pygame import (
    ENEMY_TYPES, POWERUP_COLORS, POWERUP_LABELS, Boss, Bullet, EnemyBullet,
    Explosion, FloatingText, Particle, Player, PowerUp, Ring,
)
from utils import HEIGHT, WIDTH, clamp

DIFFICULTY = [
    {"name": "Easy",   "enemy_hp": 0.8,  "fire_rate": 0.75, "damage": 0.7,  "count": 0.85, "score": 0.75},
    {"name": "Normal", "enemy_hp": 1.0,  "fire_rate": 1.0,  "damage": 1.0,  "count": 1.0,  "score": 1.0},
    {"name": "Hard",   "enemy_hp": 1.25, "fire_rate": 1.4,  "damage": 1.3,  "count": 1.2,  "score": 1.5},
]
COMBO_WINDOW = 2.5
MAX_PARTICLES = 450


class Backdrop:
    """Mirror-tiled scrolling nebula + 3 parallax star layers."""

    def __init__(self, assets, speed=26.0, seed=7):
        bg = assets.fit("background.png", w=WIDTH, h=HEIGHT)
        dark = bg.copy()
        dark.fill((150, 150, 170), special_flags=pygame.BLEND_RGB_MULT)
        self.tall = pygame.Surface((WIDTH, HEIGHT * 2)).convert()
        self.tall.blit(dark, (0, 0))
        self.tall.blit(pygame.transform.flip(dark, False, True), (0, HEIGHT))  # mirror = seamless
        self.speed = speed
        self.off = 0.0
        self.t = 0.0
        rng = random.Random(seed)
        self.stars = []
        for count, spd, size, bright in ((55, 18, 1, 120), (28, 45, 2, 180), (12, 95, 3, 235)):
            for _ in range(count):
                self.stars.append([rng.uniform(0, WIDTH), rng.uniform(0, HEIGHT), spd * rng.uniform(0.8, 1.2),
                                   size, bright, rng.uniform(0, 6.28)])

    def update(self, dt, boost=1.0):
        self.t += dt
        self.off = (self.off + self.speed * dt * boost) % (HEIGHT * 2)
        for s in self.stars:
            s[1] += s[2] * dt * boost
            if s[1] > HEIGHT:
                s[1] -= HEIGHT
                s[0] = random.uniform(0, WIDTH)

    def draw(self, surf):
        o = int(self.off)
        surf.blit(self.tall, (0, o - HEIGHT * 2))
        surf.blit(self.tall, (0, o))
        for x, y, _spd, size, bright, ph in self.stars:
            b = int(bright * (0.75 + 0.25 * math.sin(self.t * 2.0 + ph)))
            surf.fill((b, b, min(255, b + 20)), (int(x), int(y), size, size))


class GameWorld:
    def __init__(self, app):
        self.app = app
        self.assets = app.assets
        self.backdrop = Backdrop(self.assets)
        self.canvas = pygame.Surface((WIDTH, HEIGHT)).convert()
        self.white = pygame.Surface((WIDTH, HEIGHT))
        self.white.fill((255, 255, 255))
        self.input = {"left": False, "right": False, "up": False, "down": False, "fire": False}
        self.reset()

    # ------------------------------------------------------------------ setup
    def reset(self):
        self.diff = DIFFICULTY[int(self.app.save.get("difficulty", 1)) % len(DIFFICULTY)]
        self.player = Player(WIDTH / 2, HEIGHT - 110, self)
        self.enemies, self.bullets, self.enemy_bullets, self.powerups = [], [], [], []
        self.particles, self.rings, self.texts, self.explosions = [], [], [], []
        self.boss = None
        self.score = 0
        self.kills = 0
        self.shots_fired = 0
        self.shots_hit = 0
        self.combo = 0
        self.combo_t = 0.0
        self.max_combo = 0
        self.wave = 0
        self.spawn_queue = []
        self.spawn_timer = 0.0
        self.spawn_interval = 1.0
        self.break_timer = 1.2
        self.banner = None
        self.state = "playing"        # playing -> dying -> over
        self.state_t = 0.0
        self.finished = False
        self.time = 0.0
        self.shake = 0.0
        self.flash_t = 0.0
        self.set_input(False, False, False, False, False)
        self.assets.duck_music(1.0)

    def set_input(self, left, right, up, down, fire):
        self.input["left"], self.input["right"] = left, right
        self.input["up"], self.input["down"] = up, down
        self.input["fire"] = fire

    # ---------------------------------------------------------------- helpers
    def player_dead(self):
        return not self.player.alive

    def multiplier(self):
        return min(8, 1 + self.combo // 5)

    def stats(self):
        acc = 100.0 * self.shots_hit / self.shots_fired if self.shots_fired else 0.0
        return {"score": self.score, "wave": max(1, self.wave), "kills": self.kills,
                "accuracy": min(100.0, acc), "max_combo": self.max_combo, "time": self.time}

    def spawn_particles(self, x, y, n, colors, speed=160, size=4.0, life=0.6, vy_bias=0.0):
        if len(self.particles) > MAX_PARTICLES:
            return
        for _ in range(n):
            a = random.uniform(0, 6.2832)
            s = random.uniform(0.25, 1.0) * speed
            self.particles.append(Particle(x, y, math.cos(a) * s, math.sin(a) * s + vy_bias,
                                           random.uniform(0.6, 1.0) * life, random.uniform(0.6, 1.0) * size,
                                           random.choice(colors)))

    def add_ring(self, x, y, max_r, life, color, width=3):
        self.rings.append(Ring(x, y, max_r, life, color, width))

    def add_text(self, text, x, y, size=26, color=(255, 255, 255)):
        self.texts.append(FloatingText(x, y, self.assets.text(text, size, color).copy()))

    def add_shake(self, amount):
        if self.app.save.get("screen_shake", True):
            self.shake = min(18.0, max(self.shake, amount))

    def explode(self, x, y, size=70, power=1.0):
        self.explosions.append(Explosion(x, y, size, self))
        self.spawn_particles(x, y, int(22 * power), [(255, 220, 120), (255, 150, 50), (255, 90, 30), (255, 255, 255)],
                             speed=260 * power, size=5.5, life=0.7)
        self.add_ring(x, y, size * 1.1, 0.4, (255, 190, 90))
        self.assets.play("explosion.wav", 0.55 * min(1.3, power), gap=0.04)

    # ---------------------------------------------------------- enemy actions
    def fire_enemy_bullet(self, x, y, vx, vy):
        if len(self.enemy_bullets) > 160:
            return
        self.enemy_bullets.append(EnemyBullet(x, y, self, vx, vy))
        self.assets.play("enemy_shot.wav", 0.35, gap=0.08)

    def fire_aimed(self, x, y, speed, spread=0.0):
        p = self.player
        ang = math.atan2(p.x - x, max(30.0, p.y - y)) + spread  # 0 = straight down
        self.fire_enemy_bullet(x, y, math.sin(ang) * speed, math.cos(ang) * speed)

    def spawn_enemy(self, kind, x=None, y=None):
        if kind == "boss":
            tier = max(0, self.wave // 5 - 1)
            e = Boss((WIDTH / 2, -110), self, tier)
            self.boss = e
            self.assets.play("warning.wav", 0.9)
        else:
            cls = ENEMY_TYPES.get(kind, ENEMY_TYPES["grunt"])
            if x is None:
                x = random.uniform(50, WIDTH - 50)
            e = cls((x, -50 if y is None else y), self)
        self.enemies.append(e)
        return e

    # -------------------------------------------------------------- waves
    def build_wave(self, n):
        if n % 5 == 0:
            queue = ["boss"] + ["fast" if i % 2 else "grunt" for i in range(4 + n // 5)]
            self.spawn_interval = 1.6
        else:
            count = min(44, int((7 + 2.6 * n) * self.diff["count"]))
            wf = 0 if n < 2 else min(80, 30 + 4 * n)
            wa = 0 if n < 3 else min(55, 10 + 4 * n)
            queue = random.choices(["grunt", "fast", "armored"], weights=[100, wf, wa], k=count)
            self.spawn_interval = max(0.3, 1.15 - 0.05 * n)
        return queue

    def start_wave(self, n):
        self.wave = n
        self.spawn_queue = self.build_wave(n)
        self.spawn_timer = 1.5
        boss = n % 5 == 0
        self.banner = ["WARNING: BOSS APPROACHING" if boss else "WAVE %d" % n,
                       "Prepare for battle" if boss else "Get ready", 2.4, 2.4, boss]
        if not boss:
            self.assets.play("wave.wav", 0.7)

    def max_alive(self):
        return min(16, 8 + self.wave // 2)

    # ------------------------------------------------------------- game events
    def on_enemy_escaped(self, e):
        self.combo = 0

    def on_enemy_killed(self, e):
        self.kills += 1
        self.combo += 1
        self.combo_t = COMBO_WINDOW
        self.max_combo = max(self.max_combo, self.combo)
        pts = int(e.points * self.multiplier() * self.diff["score"])
        self.score += pts
        self.add_text("+%d" % pts, e.x, e.y - 10, 24, (255, 240, 140))
        self.explode(e.x, e.y, e.w, 1.0 if e.name != "armored" else 1.3)
        self.add_shake(3 if e.name != "armored" else 5)
        if random.random() < e.drop_chance:
            self.drop_powerup(e.x, e.y)

    def on_boss_killed(self, b):
        self.kills += 1
        pts = int(b.points * self.multiplier() * self.diff["score"])
        self.score += pts
        self.add_text("BOSS DOWN  +%d" % pts, b.x, b.y, 34, (255, 230, 120))
        for _ in range(9):
            self.explode(b.x + random.uniform(-80, 80), b.y + random.uniform(-70, 70), random.randint(70, 130), 1.4)
        self.add_ring(b.x, b.y, 380, 0.9, (255, 220, 140), 5)
        self.add_shake(16)
        self.flash_t = 0.5
        for e in self.enemy_bullets:
            e.dead = True
            self.spawn_particles(e.x, e.y, 2, [(255, 200, 120)], speed=80, size=3, life=0.4)
        self.drop_powerup(b.x - 40, b.y, "repair")
        self.drop_powerup(b.x + 40, b.y, random.choice(["triple", "rapid", "shield", "bomb"]))
        self.boss = None

    def on_player_hit(self, dmg):
        self.combo = 0
        self.add_shake(10)
        p = self.player
        self.spawn_particles(p.x, p.y, 14, [(255, 120, 80), (255, 220, 160)], speed=220, size=4, life=0.5)
        self.assets.play("hit.wav", 0.8, gap=0.05)
        if p.hp <= 0:
            self.on_player_dead()

    def on_player_dead(self):
        p = self.player
        p.hp = 0
        p.alive = False
        self.state = "dying"
        self.state_t = 1.9
        for _ in range(5):
            self.explode(p.x + random.uniform(-25, 25), p.y + random.uniform(-25, 25), random.randint(70, 120), 1.4)
        self.add_ring(p.x, p.y, 260, 0.8, (255, 160, 90), 4)
        self.add_shake(18)
        self.assets.duck_music(0.35)

    def drop_powerup(self, x, y, kind=None):
        if kind is None:
            hurt = self.player.hp < 60
            weights = {"rapid": 24, "triple": 22, "shield": 20, "repair": 30 if hurt else 10, "bomb": 9}
            kind = random.choices(list(weights), weights=list(weights.values()), k=1)[0]
        self.powerups.append(PowerUp((clamp(x, 25, WIDTH - 25), y), self, kind))

    def use_bomb(self):
        p = self.player
        if self.state != "playing" or p.bombs <= 0:
            return
        p.bombs -= 1
        self.flash_t = 0.55
        self.add_shake(14)
        self.add_ring(p.x, p.y, 700, 0.8, (255, 230, 160), 6)
        self.add_ring(p.x, p.y, 480, 0.6, (255, 140, 80), 4)
        self.assets.play("bomb.wav", 1.0)
        for b in self.enemy_bullets:
            b.dead = True
            self.spawn_particles(b.x, b.y, 3, [(255, 200, 120)], speed=90, size=3, life=0.4)
        for e in list(self.enemies):
            e.take_damage(260 if e.kind != "boss" else 180)

    # ----------------------------------------------------------------- update
    def update(self, dt):
        dt = clamp(dt, 0.0, 0.05)
        self.time += dt
        self.shake = max(0.0, self.shake - 40.0 * dt)
        self.flash_t = max(0.0, self.flash_t - dt)
        self.backdrop.update(dt)

        if self.state == "playing":
            self.player.update(dt)
            self._update_waves(dt)
            self._update_actors(dt)
            self._collisions()
            if self.combo > 0:
                self.combo_t -= dt
                if self.combo_t <= 0:
                    self.combo = 0
        else:
            self._update_actors(dt)
            if self.state == "dying":
                self.state_t -= dt
                if self.state_t <= 0:
                    self.state = "over"
                    self.finished = True
        self._sweep()

    def _update_waves(self, dt):
        if self.banner:
            self.banner[2] -= dt
            if self.banner[2] <= 0:
                self.banner = None
        if self.break_timer > 0:
            self.break_timer -= dt
            if self.break_timer <= 0:
                self.start_wave(self.wave + 1)
            return
        if self.spawn_queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                if len(self.enemies) < self.max_alive() or self.spawn_queue[0] == "boss":
                    self.spawn_enemy(self.spawn_queue.pop(0))
                    self.spawn_timer = self.spawn_interval * random.uniform(0.8, 1.2)
                else:
                    self.spawn_timer = 0.2
        elif not self.enemies:
            bonus = int(100 * self.wave * self.diff["score"])
            self.score += bonus
            self.player.heal(10)
            self.banner = ["WAVE %d CLEARED" % self.wave, "Bonus +%d" % bonus, 2.2, 2.2, False]
            self.assets.play("wave.wav", 0.7)
            self.break_timer = 2.6

    def _update_actors(self, dt):
        for group in (self.enemies, self.bullets, self.enemy_bullets, self.powerups,
                      self.particles, self.rings, self.texts, self.explosions):
            for obj in list(group):
                obj.update(dt)

    def _sweep(self):
        self.enemies = [e for e in self.enemies if not e.dead]
        self.bullets = [b for b in self.bullets if not b.dead]
        self.enemy_bullets = [b for b in self.enemy_bullets if not b.dead]
        self.powerups = [p for p in self.powerups if not p.dead]
        self.particles = [p for p in self.particles if p.life > 0]
        self.rings = [r for r in self.rings if r.life > 0]
        self.texts = [t for t in self.texts if t.life > 0]
        self.explosions = [x for x in self.explosions if x.life > 0]
        if self.boss is not None and self.boss.dead:
            self.boss = None

    def _collisions(self):
        # player bullets -> enemies
        for b in self.bullets:
            if b.dead:
                continue
            br = b.get_rect()
            for e in self.enemies:
                if e.dead:
                    continue
                if br.colliderect(e.get_rect()):
                    b.dead = True
                    self.shots_hit += 1
                    e.take_damage(b.damage)
                    self.spawn_particles(b.x, b.y, 4, [(120, 200, 255), (255, 255, 255)], speed=140, size=3, life=0.3)
                    break
        p = self.player
        if not p.alive:
            return
        pr = p.get_rect()
        # enemy bullets -> player
        for b in self.enemy_bullets:
            if not b.dead and pr.colliderect(b.get_rect()):
                b.dead = True
                p.hit(b.damage)
                if not p.alive:
                    return
        # enemies -> player (ramming)
        for e in self.enemies:
            if e.dead or not pr.colliderect(e.get_rect()):
                continue
            if e.kind == "boss":
                p.hit(30)
            else:
                took = p.hit(22)
                if took or p.effects["shield"] > 0:
                    e.take_damage(10 ** 6)  # ram kills it (and scores) but stings
            if not p.alive:
                return
        # pickups
        for u in self.powerups:
            if not u.dead and pr.colliderect(u.get_rect()):
                u.apply(p)
                self.assets.play("pickup.wav", 0.8)
                self.add_text(POWERUP_LABELS[u.power], p.x, p.y - 50, 26, POWERUP_COLORS[u.power])
                self.add_ring(p.x, p.y, 70, 0.4, POWERUP_COLORS[u.power], 3)

    # ------------------------------------------------------------------- draw
    def draw(self, screen):
        c = self.canvas
        self.backdrop.draw(c)
        for group in (self.powerups, self.enemies, self.bullets, self.enemy_bullets):
            for obj in group:
                obj.draw(c)
        self.player.draw(c)
        for group in (self.explosions, self.particles, self.rings, self.texts):
            for obj in group:
                obj.draw(c)
        if self.flash_t > 0:
            self.white.set_alpha(int(200 * self.flash_t / 0.55))
            c.blit(self.white, (0, 0))
        if self.shake > 0.5:
            ox = random.randint(-int(self.shake), int(self.shake))
            oy = random.randint(-int(self.shake), int(self.shake))
            screen.fill((0, 0, 0))
            screen.blit(c, (ox, oy))
        else:
            screen.blit(c, (0, 0))
        self.draw_hud(screen)

    def draw_hud(self, screen):
        a = self.assets
        p = self.player
        hi = max(self.app.save.get("high_score", 0), self.score)
        # score + high score
        screen.blit(a.text("%d" % self.score, 42, (255, 255, 255)), (14, 8))
        col = (255, 220, 90) if self.score >= self.app.save.get("high_score", 0) and self.score > 0 else (170, 190, 230)
        screen.blit(a.text("BEST %d" % hi, 22, col), (16, 44))
        # wave
        w = a.text("WAVE %d" % max(1, self.wave), 28, (150, 210, 255))
        screen.blit(w, (WIDTH // 2 - w.get_width() // 2, 8))
        # health
        bx, by, bw, bh = WIDTH - 224, 14, 200, 16
        heart = a.fit("heart.png", w=24)
        screen.blit(heart, (bx - 30, by - 4))
        pygame.draw.rect(screen, (20, 26, 40), (bx - 2, by - 2, bw + 4, bh + 4), border_radius=5)
        ratio = clamp(p.hp / p.MAX_HP, 0.0, 1.0)
        hc = (80, 220, 100) if ratio > 0.55 else (240, 200, 60) if ratio > 0.28 else (240, 70, 60)
        if ratio > 0:
            pygame.draw.rect(screen, hc, (bx, by, int(bw * ratio), bh), border_radius=4)
        # active effects
        y = by + 30
        for kind, label in (("shield", "SHIELD"), ("rapid", "RAPID"), ("triple", "TRIPLE")):
            t = p.effects[kind]
            if t > 0:
                col = POWERUP_COLORS[kind]
                screen.blit(a.text(label, 20, col), (bx, y))
                pygame.draw.rect(screen, (20, 26, 40), (bx + 74, y + 4, 126, 8), border_radius=3)
                full = {"shield": 8.0, "rapid": 10.0, "triple": 12.0}[kind]
                pygame.draw.rect(screen, col, (bx + 74, y + 4, int(126 * clamp(t / full, 0, 1)), 8), border_radius=3)
                y += 22
        # bombs
        bt = a.text("BOMB [B]", 20, (255, 140, 120))
        screen.blit(bt, (WIDTH - 20 - bt.get_width() - 66, HEIGHT - 32))
        for i in range(3):
            colr = (255, 90, 70) if i < p.bombs else (60, 40, 44)
            pygame.draw.circle(screen, colr, (WIDTH - 70 + i * 22, HEIGHT - 22), 8)
            pygame.draw.circle(screen, (255, 230, 220) if i < p.bombs else (90, 70, 74), (WIDTH - 70 + i * 22, HEIGHT - 22), 8, 1)
        # combo
        if self.combo >= 2:
            m = self.multiplier()
            ct = a.text("COMBO x%d" % m, 32, (255, 200, 80) if m < 4 else (255, 120, 60))
            screen.blit(ct, (16, HEIGHT - 62))
            screen.blit(a.text("%d kills" % self.combo, 20, (220, 220, 240)), (18, HEIGHT - 30))
            pygame.draw.rect(screen, (20, 26, 40), (160, HEIGHT - 52, 100, 8), border_radius=3)
            pygame.draw.rect(screen, (255, 200, 80), (160, HEIGHT - 52, int(100 * clamp(self.combo_t / COMBO_WINDOW, 0, 1)), 8), border_radius=3)
        # boss bar
        if self.boss is not None and not self.boss.dead:
            bw2 = 360
            x0 = WIDTH // 2 - bw2 // 2
            screen.blit(a.text("BOSS", 22, (255, 120, 110)), (x0, 38))
            pygame.draw.rect(screen, (30, 18, 22), (x0 - 2, 58, bw2 + 4, 14), border_radius=5)
            r = clamp(self.boss.hp / self.boss.max_hp, 0.0, 1.0)
            if r > 0:
                pygame.draw.rect(screen, (230, 60, 70), (x0, 60, int(bw2 * r), 10), border_radius=4)
        # banner
        if self.banner:
            title, sub, t, total, alert = self.banner
            k = t / total
            alpha = int(255 * clamp(min(k * 4, (1 - k) * 6 + 0.3, 1.0), 0, 1))
            color = (255, 90, 80) if alert else (255, 255, 255)
            s = a.text(title, 64 if not alert else 48, color).copy()
            s.set_alpha(alpha)
            screen.blit(s, (WIDTH // 2 - s.get_width() // 2, HEIGHT // 2 - 130))
            s2 = a.text(sub, 28, (200, 215, 245)).copy()
            s2.set_alpha(alpha)
            screen.blit(s2, (WIDTH // 2 - s2.get_width() // 2, HEIGHT // 2 - 80))
