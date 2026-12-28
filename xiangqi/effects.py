"""Particles, shockwaves, floating text, and confetti."""

import math
import random

import pygame


def ease_out_cubic(t):
    return 1.0 - (1.0 - max(0.0, min(1.0, t))) ** 3


def ease_in_out_quad(t):
    t = max(0.0, min(1.0, t))
    return 2 * t * t if t < 0.5 else 1 - (-2 * t + 2) ** 2 / 2


def lerp_color(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def vertical_gradient(size, top_color, bottom_color):
    """Opaque alpha surface (SRCALPHA keeps alpha=255 when scanlines are blitted on top)."""
    width, height = size
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    for y in range(height):
        pygame.draw.line(surface, lerp_color(top_color, bottom_color, y / max(1, height - 1)),
                         (0, y), (width, y))
    return surface


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "color", "radius", "life", "max_life", "gravity", "drag")

    def __init__(self, x, y, color, vx=0.0, vy=0.0, life=0.6, radius=4.0, gravity=420.0, drag=0.98):
        self.x, self.y, self.vx, self.vy = float(x), float(y), float(vx), float(vy)
        self.color, self.radius, self.life, self.max_life = tuple(color[:3]), float(radius), float(life), float(life)
        self.gravity, self.drag = float(gravity), float(drag)

    def update(self, dt):
        self.vy += self.gravity * dt
        self.vx *= self.drag ** (dt * 60)
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.life -= dt
        return self.life > 0

    def draw(self, surface):
        t = max(0.0, self.life / self.max_life)
        pygame.draw.circle(surface, (*self.color, int(255 * min(1.0, t * 1.6))),
                           (int(self.x), int(self.y)), max(1, int(self.radius * (0.35 + 0.65 * t))))


class Shockwave:
    __slots__ = ("x", "y", "color", "max_radius", "life", "max_life")

    def __init__(self, x, y, color, max_radius=78.0, life=0.42):
        self.x, self.y, self.color = float(x), float(y), tuple(color[:3])
        self.max_radius, self.life, self.max_life = float(max_radius), float(life), float(life)

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surface):
        t = 1.0 - max(0.0, self.life / self.max_life)
        if (alpha := int(200 * (1.0 - t))) > 0:
            pygame.draw.circle(surface, (*self.color, alpha), (int(self.x), int(self.y)),
                               max(1, int(self.max_radius * ease_out_cubic(t))), 4)


class FloatingText:
    __slots__ = ("text", "x", "y", "color", "font", "life", "max_life", "rise")

    def __init__(self, text, x, y, color, font=None, life=0.95, rise=46.0):
        self.text, self.x, self.y, self.color = text, float(x), float(y), tuple(color[:3])
        self.font = font or pygame.font.SysFont("Arial", 24, bold=True)
        self.life = self.max_life = float(life)
        self.rise = float(rise)

    def update(self, dt):
        self.life -= dt
        self.y -= self.rise * dt
        return self.life > 0

    def draw(self, surface):
        alpha = int(255 * min(1.0, max(0.0, self.life / self.max_life) * 2.0))
        for color, shift, a in ((self.color, (0, 0), alpha), ((0, 0, 0), (2, 2), alpha * 3 // 5)):
            rendered = self.font.render(self.text, True, color)
            rendered.set_alpha(a)
            surface.blit(rendered, rendered.get_rect(center=(int(self.x) + shift[0], int(self.y) + shift[1])))


class Confetti:
    COLORS = ((255, 94, 86), (62, 166, 255), (255, 210, 63),
              (74, 222, 128), (190, 120, 255), (255, 246, 222))

    def __init__(self, width=1060, height=900):
        self.width, self.height, self.particles = width, height, []

    def burst(self, count=90):
        for _ in range(count):
            self.particles.append([
                random.uniform(0, self.width), random.uniform(-self.height * 0.4, 0),
                random.uniform(-40, 40), random.uniform(120, 300), random.choice(self.COLORS),
                random.randint(5, 11), random.uniform(0, math.tau), random.uniform(-4, 4),
                random.uniform(2.5, 5.0), random.uniform(20, 70), random.uniform(0, math.tau),
            ])

    def update(self, dt):
        alive = []
        for p in self.particles:
            p[0] += (p[2] + math.sin(p[10]) * p[9]) * dt
            p[1] += p[3] * dt
            p[3] += 120.0 * dt
            p[6] += p[7] * dt
            p[8] -= dt
            p[10] += dt * 4.0
            if p[8] > 0 and p[1] < 980:
                alive.append(p)
        self.particles = alive

    def draw(self, surface):
        for x, y, _, _, color, size, angle, *_ in self.particles:
            c, s, hw, hh = math.cos(angle), math.sin(angle), size, size * 0.5
            pygame.draw.polygon(surface, color, [
                (x + dx * c - dy * s, y + dx * s + dy * c)
                for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))
            ])


def spawn_burst(particles, x, y, color, count=18, speed=(90, 320)):
    for _ in range(count):
        angle, velocity = random.uniform(0, math.tau), random.uniform(*speed)
        particles.append(Particle(x, y, color, vx=math.cos(angle) * velocity,
                                  vy=math.sin(angle) * velocity - random.uniform(30, 130),
                                  life=random.uniform(0.35, 0.75), radius=random.uniform(2.5, 5.5)))
