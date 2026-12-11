# entities_pygame.py - everything that lives in the game world.
#
# Conventions: positions are CENTER coordinates (x, y). Entities are never
# removed while the world iterates; they set `dead = True` and the world
# sweeps them at the end of the frame. All timers are driven by `dt`, so
# pausing the game can never leave a timer running.
import math
import random

import pygame

from utils import HEIGHT, WIDTH, clamp

POWERUP_COLORS = {
    "rapid": (60, 160, 255),
    "triple": (255, 170, 40),
    "shield": (60, 230, 230),
    "repair": (80, 230, 100),
    "bomb": (255, 80, 70),
}
POWERUP_LABELS = {
    "rapid": "RAPID FIRE",
    "triple": "TRIPLE SHOT",
    "shield": "SHIELD",
    "repair": "REPAIR +35",
    "bomb": "NOVA BOMB +1",
}
POWERUP_DURATION = {"rapid": 10.0, "triple": 12.0, "shield": 8.0}


class Entity:
    kind = "entity"

    def __init__(self, x, y, image, game, hit_scale=0.7):
        self.x = float(x)
        self.y = float(y)
        self.game = game
        self.image = image
        self.w, self.h = image.get_size()
        self.hit_w = self.w * hit_scale
        self.hit_h = self.h * hit_scale
        self.dead = False
        self.flash = 0.0
        self.age = 0.0

    @property
    def pos(self):
        return (self.x, self.y)

    def get_rect(self):
        return pygame.Rect(int(self.x - self.hit_w / 2), int(self.y - self.hit_h / 2),
                           max(1, int(self.hit_w)), max(1, int(self.hit_h)))

    def update(self, dt):
        self.age += dt
        if self.flash > 0:
            self.flash = max(0.0, self.flash - dt)

    def draw(self, surf):
        img = self.game.assets.flash(self.image) if self.flash > 0 else self.image
        surf.blit(img, (int(self.x - self.w / 2), int(self.y - self.h / 2)))


# ---------------------------------------------------------------- projectiles
class Bullet(Entity):
    """Player projectile."""
    kind = "bullet"

    def __init__(self, x, y, game, angle=0.0, speed=720.0, damage=50):
        super().__init__(x, y, game.assets.fit("bullet.png", h=34), game, hit_scale=0.9)
        self.hit_w = 12
        self.vx = math.sin(angle) * speed
        self.vy = -math.cos(angle) * speed
        self.damage = damage

    def update(self, dt):
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.y < -40 or self.x < -40 or self.x > WIDTH + 40:
            self.dead = True

    def draw(self, surf):
        g = self.game.assets.glow(22, (60, 140, 255))
        surf.blit(g, (int(self.x - 22), int(self.y - 22)), special_flags=pygame.BLEND_RGB_ADD)
        super().draw(surf)


class EnemyBullet(Entity):
    kind = "enemy_bullet"

    def __init__(self, x, y, game, vx, vy, damage=12):
        super().__init__(x, y, game.assets.glow(10, (255, 90, 60)), game, hit_scale=0.8)
        self.vx = vx
        self.vy = vy
        self.damage = damage

    def update(self, dt):
        self.age += dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.y > HEIGHT + 30 or self.y < -60 or self.x < -40 or self.x > WIDTH + 40:
            self.dead = True

    def draw(self, surf):
        g = self.game.assets.glow(16, (255, 80, 50))
        surf.blit(g, (int(self.x - 16), int(self.y - 16)), special_flags=pygame.BLEND_RGB_ADD)
        pygame.draw.circle(surf, (255, 235, 200), (int(self.x), int(self.y)), 4)


# --------------------------------------------------------------------- player
class Player(Entity):
    kind = "player"
    MAX_HP = 100

    def __init__(self, x, y, game):
        super().__init__(x, y, game.assets.fit("player.png", w=84), game, hit_scale=0.5)
        self.speed = 430.0
        self.hp = float(self.MAX_HP)
        self.invuln = 0.0
        self.fire_cd = 0.0
        self.bombs = 1
        self.effects = {"rapid": 0.0, "triple": 0.0, "shield": 0.0}
        self.shield_hit = 0.0
        self.trail_t = 0.0
        self.alive = True

    # -- state helpers
    def add_effect(self, kind):
        if kind in self.effects:
            self.effects[kind] = POWERUP_DURATION[kind]
        elif kind == "repair":
            self.heal(35)
        elif kind == "bomb":
            self.bombs = min(3, self.bombs + 1)

    def heal(self, amount):
        self.hp = min(float(self.MAX_HP), self.hp + amount)

    def hit(self, dmg):
        """Returns True if damage was actually taken."""
        g = self.game
        if not self.alive:
            return False
        if self.effects["shield"] > 0:
            self.shield_hit = 0.25
            g.assets.play("shield.wav", 0.7, gap=0.12)
            return False
        if self.invuln > 0:
            return False
        dmg *= g.diff["damage"]
        self.hp -= dmg
        self.invuln = 1.0
        g.on_player_hit(dmg)
        return True

    # -- per frame
    def update(self, dt):
        if not self.alive:
            return
        g = self.game
        inp = g.input
        self.age += dt
        dx = (1 if inp["right"] else 0) - (1 if inp["left"] else 0)
        dy = (1 if inp["down"] else 0) - (1 if inp["up"] else 0)
        if dx and dy:
            dx *= 0.7071
            dy *= 0.7071
        self.x = clamp(self.x + dx * self.speed * dt, self.w / 2, WIDTH - self.w / 2)
        self.y = clamp(self.y + dy * self.speed * dt, HEIGHT * 0.42, HEIGHT - self.h / 2 - 6)

        self.invuln = max(0.0, self.invuln - dt)
        self.shield_hit = max(0.0, self.shield_hit - dt)
        self.fire_cd = max(0.0, self.fire_cd - dt)
        for k in self.effects:
            if self.effects[k] > 0:
                self.effects[k] = max(0.0, self.effects[k] - dt)

        if inp["fire"] and self.fire_cd <= 0:
            self.fire()

        # engine trail
        self.trail_t -= dt
        if self.trail_t <= 0:
            self.trail_t = 0.03
            g.spawn_particles(self.x + random.uniform(-6, 6), self.y + self.h * 0.38, 1,
                              [(255, 170, 60), (255, 110, 40)], speed=40, size=3.5, life=0.35, vy_bias=120)

    def fire(self):
        g = self.game
        rapid = self.effects["rapid"] > 0
        self.fire_cd = 0.11 if rapid else 0.22
        y = self.y - self.h * 0.42
        if self.effects["triple"] > 0:
            shots = [(-0.2, -14), (0.0, 0), (0.2, 14)]
        else:
            shots = [(0.0, 0)]
        for angle, off in shots:
            g.bullets.append(Bullet(self.x + off, y, g, angle=angle))
        g.shots_fired += len(shots)
        g.assets.play("laser.wav", 0.5, gap=0.05)

    def draw(self, surf):
        if not self.alive:
            return
        x, y = int(self.x), int(self.y)
        # engine flames
        fl = 12 + random.randint(0, 9)
        for ox in (-16, 16):
            pygame.draw.polygon(surf, (255, 120, 30), [(x + ox - 6, y + 30), (x + ox + 6, y + 30), (x + ox, y + 30 + fl)])
            pygame.draw.polygon(surf, (255, 235, 140), [(x + ox - 3, y + 30), (x + ox + 3, y + 30), (x + ox, y + 30 + int(fl * 0.6))])
        blink = self.invuln > 0 and int(self.invuln * 20) % 2 == 0
        if not blink:
            super().draw(surf)
        sh = self.effects["shield"]
        if sh > 0 and (sh > 2.0 or int(sh * 8) % 2 == 0):
            glow = self.game.assets.glow(74, (40, 200, 220) if self.shield_hit <= 0 else (200, 255, 255))
            surf.blit(glow, (x - 74, y - 74), special_flags=pygame.BLEND_RGB_ADD)
            pygame.draw.circle(surf, (120, 245, 255), (x, y), 58, 2)


# --------------------------------------------------------------------- enemies
class Enemy(Entity):
    """Base enemy; also the basic 'grunt'."""
    kind = "enemy"
    name = "grunt"
    base_hp = 50
    base_speed = 115.0
    points_value = 10
    drop_chance = 0.07
    image_name = "enemy.png"
    size_w = 70
    hit_scale = 0.7

    def __init__(self, pos, game_ref=None):
        game = game_ref
        super().__init__(pos[0], pos[1], game.assets.fit(self.image_name, w=self.size_w), game, self.hit_scale)
        wave = game.wave
        self.max_hp = self.base_hp * (1 + 0.07 * (wave - 1)) * game.diff["enemy_hp"]
        self.hp = self.max_hp
        self.speed = self.base_speed * min(1.5, 1 + 0.025 * (wave - 1))
        self.points = self.points_value
        self.x0 = self.x
        self.phase = random.uniform(0, 6.28)
        self.fire_interval = None
        self.fire_timer = 0.0
        self.escaped = False
        self.setup()

    def setup(self):
        self.amp = random.uniform(30, 70)
        self.freq = random.uniform(0.9, 1.6)
        if self.game.wave >= 4:
            self.fire_interval = 3.4
        self.fire_timer = random.uniform(1.0, 3.0)

    def move(self, dt):
        self.y += self.speed * dt
        self.x = clamp(self.x0 + self.amp * math.sin(self.age * self.freq + self.phase), self.w / 2, WIDTH - self.w / 2)

    def update(self, dt):
        super().update(dt)
        self.move(dt)
        if self.fire_interval and self.y > 30 and not self.game.player_dead():
            self.fire_timer -= dt
            if self.fire_timer <= 0:
                self.fire_timer = self.fire_interval / self.game.diff["fire_rate"] * random.uniform(0.8, 1.25)
                self.shoot()
        if self.y - self.h / 2 > HEIGHT + 10:
            self.dead = True
            self.escaped = True
            self.game.on_enemy_escaped(self)

    def shoot(self):
        self.game.fire_aimed(self.x, self.y + self.h * 0.4, 230)

    def take_damage(self, amount):
        if self.dead:
            return False
        self.hp -= amount
        self.flash = 0.08
        if self.hp <= 0:
            self.dead = True
            self.game.on_enemy_killed(self)
            return True
        return False


class FastEnemy(Enemy):
    name = "fast"
    base_hp = 40
    base_speed = 200.0
    points_value = 20
    drop_chance = 0.10
    image_name = "fast_enemy.png"
    size_w = 66

    def setup(self):
        self.vx = random.choice((-1, 1)) * random.uniform(170, 240)
        self.turn_t = random.uniform(0.5, 1.0)

    def move(self, dt):
        self.y += self.speed * dt
        self.x += self.vx * dt
        self.turn_t -= dt
        lo, hi = self.w / 2, WIDTH - self.w / 2
        if self.x < lo or self.x > hi:
            self.x = clamp(self.x, lo, hi)
            self.vx = -self.vx
            self.turn_t = random.uniform(0.5, 1.0)
        elif self.turn_t <= 0:
            self.vx = -self.vx
            self.turn_t = random.uniform(0.5, 1.0)


class ArmoredEnemy(Enemy):
    name = "armored"
    base_hp = 200
    base_speed = 62.0
    points_value = 50
    drop_chance = 0.30
    image_name = "armored_enemy.png"
    size_w = 62
    hit_scale = 0.75

    def setup(self):
        self.amp = random.uniform(10, 25)
        self.freq = random.uniform(0.5, 0.9)
        self.fire_interval = 2.4 if self.game.wave >= 2 else None
        self.fire_timer = random.uniform(1.0, 2.2)

    def shoot(self):
        for off in (-12, 12):  # slow twin shots
            self.game.fire_enemy_bullet(self.x + off, self.y + self.h * 0.4, 0, 210)


class Boss(Entity):
    kind = "boss"
    name = "boss"

    def __init__(self, pos, game_ref=None, tier=0):
        game = game_ref
        super().__init__(pos[0], pos[1], game.assets.fit("icon.png", w=190, flip_y=True), game, hit_scale=0.8)
        self.tier = tier
        self.max_hp = (1300 + 550 * tier) * game.diff["enemy_hp"]
        self.hp = self.max_hp
        self.points = 1500 + 500 * tier
        self.entering = True
        self.dir = random.choice((-1, 1))
        self.fire_t = 2.0
        self.fan_t = 3.0
        self.summon_t = 6.0
        self.spiral = 0.0
        self.spiral_t = 0.0
        self.escaped = False

    @property
    def phase(self):
        r = self.hp / self.max_hp
        return 1 if r > 0.66 else 2 if r > 0.33 else 3

    def update(self, dt):
        super().update(dt)
        g = self.game
        if self.entering:
            self.y += 110 * dt
            if self.y >= 140:
                self.y = 140
                self.entering = False
            return
        self.x += self.dir * (90 + 25 * self.tier) * dt
        lo, hi = self.w / 2 + 10, WIDTH - self.w / 2 - 10
        if self.x < lo or self.x > hi:
            self.x = clamp(self.x, lo, hi)
            self.dir = -self.dir
        self.y = 140 + 10 * math.sin(self.age * 1.3)
        if g.player_dead():
            return
        rate = g.diff["fire_rate"]
        ph = self.phase
        if ph in (1, 2):
            self.fire_t -= dt
            if self.fire_t <= 0:
                self.fire_t = (1.5 if ph == 1 else 1.2) / rate
                if ph == 1:
                    self.fan(5, 1.2, 230)
                else:
                    g.fire_aimed(self.x, self.y + 70, 300)
                    g.fire_aimed(self.x - 30, self.y + 60, 300, spread=0.12)
                    g.fire_aimed(self.x + 30, self.y + 60, 300, spread=-0.12)
        if ph >= 2:
            self.fan_t -= dt
            if self.fan_t <= 0:
                self.fan_t = 2.8 / rate
                self.fan(7, 1.7, 250)
        if ph == 3:
            self.spiral += dt * 6.0
            self.spiral_t -= dt
            if self.spiral_t <= 0:
                self.spiral_t = 0.2 / rate
                a = self.spiral
                g.fire_enemy_bullet(self.x, self.y + 60, math.sin(a) * 220, 150 + abs(math.cos(a)) * 120)
            self.summon_t -= dt
            if self.summon_t <= 0:
                self.summon_t = 7.0
                g.spawn_enemy("fast", x=self.x - 60, y=self.y + 60)
                g.spawn_enemy("fast", x=self.x + 60, y=self.y + 60)

    def fan(self, n, spread, speed):
        for i in range(n):
            a = -spread / 2 + spread * i / max(1, n - 1)
            self.game.fire_enemy_bullet(self.x, self.y + 70, math.sin(a) * speed, math.cos(a) * speed)

    def take_damage(self, amount):
        if self.dead or self.entering:
            return False
        self.hp -= amount
        self.flash = 0.06
        if self.hp <= 0:
            self.dead = True
            self.game.on_boss_killed(self)
            return True
        return False


ENEMY_TYPES = {"grunt": Enemy, "fast": FastEnemy, "armored": ArmoredEnemy}


# --------------------------------------------------------------------- pickups
class PowerUp(Entity):
    kind = "powerup"

    def __init__(self, pos, game_ref=None, power="rapid"):
        game = game_ref
        self.power = power
        self.color = POWERUP_COLORS[power]
        super().__init__(pos[0], pos[1], game.assets.powerup_icon(power, self.color), game, hit_scale=0.9)
        self.base_x = float(pos[0])
        self.speed = 115.0

    def update(self, dt):
        super().update(dt)
        p = self.game.player
        self.y += self.speed * dt
        pulled = False
        if p.alive:
            dx, dy = p.x - self.x, p.y - self.y
            d = math.hypot(dx, dy)
            if 1 < d < 120:  # gentle magnet
                self.base_x += dx / d * 280 * dt
                self.y += dy / d * 280 * dt
                pulled = True
        self.x = self.base_x + (0 if pulled else math.sin(self.age * 2.2) * 16)
        if self.y > HEIGHT + 30:
            self.dead = True

    def draw(self, surf):
        pulse = 0.5 + 0.5 * math.sin(self.age * 5)
        r = 30
        g = self.game.assets.glow(r, tuple(int(c * (0.6 + 0.4 * pulse)) for c in self.color))
        surf.blit(g, (int(self.x - r), int(self.y - r)), special_flags=pygame.BLEND_RGB_ADD)
        super().draw(surf)

    def apply(self, player):
        player.add_effect(self.power)
        self.dead = True


# --------------------------------------------------------------------- effects
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "drag")

    def __init__(self, x, y, vx, vy, life, size, color, drag=1.5):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max_life = life
        self.size = size
        self.color = color
        self.drag = drag

    def update(self, dt):
        self.life -= dt
        k = max(0.0, 1.0 - self.drag * dt)
        self.vx *= k
        self.vy *= k
        self.x += self.vx * dt
        self.y += self.vy * dt

    def draw(self, surf):
        t = max(0.0, self.life / self.max_life)
        r = max(1, int(self.size * t))
        c = (int(self.color[0] * t), int(self.color[1] * t), int(self.color[2] * t))
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), r)


class Ring:
    __slots__ = ("x", "y", "r", "max_r", "life", "max_life", "color", "width")

    def __init__(self, x, y, max_r, life, color, width=3):
        self.x, self.y, self.r, self.max_r = x, y, 4.0, max_r
        self.life = self.max_life = life
        self.color = color
        self.width = width

    def update(self, dt):
        self.life -= dt
        t = 1.0 - max(0.0, self.life / self.max_life)
        self.r = 4 + (self.max_r - 4) * (1 - (1 - t) ** 2)

    def draw(self, surf):
        t = max(0.0, self.life / self.max_life)
        c = (int(self.color[0] * t), int(self.color[1] * t), int(self.color[2] * t))
        pygame.draw.circle(surf, c, (int(self.x), int(self.y)), max(2, int(self.r)), self.width)


class FloatingText:
    __slots__ = ("x", "y", "life", "max_life", "surf")

    def __init__(self, x, y, surf, life=0.9):
        self.x, self.y, self.surf = x, y, surf
        self.life = self.max_life = life

    def update(self, dt):
        self.life -= dt
        self.y -= 42 * dt

    def draw(self, surf):
        self.surf.set_alpha(int(255 * max(0.0, min(1.0, self.life / self.max_life * 1.6))))
        surf.blit(self.surf, (int(self.x - self.surf.get_width() / 2), int(self.y)))


class Explosion:
    """Sprite flash that plays on top of the particle burst."""

    def __init__(self, x, y, size, game):
        self.x, self.y = x, y
        self.life = self.max_life = 0.32
        self.base = game.assets.fit("explosion.png", w=max(8, int(size * 1.6)))

    def update(self, dt):
        self.life -= dt

    def draw(self, surf):
        t = 1.0 - max(0.0, self.life / self.max_life)
        k = 0.6 + 0.8 * t
        w = max(4, int(self.base.get_width() * k))
        h = max(4, int(self.base.get_height() * k))
        img = pygame.transform.scale(self.base, (w, h))
        surf.blit(img, (int(self.x - w / 2), int(self.y - h / 2)))
