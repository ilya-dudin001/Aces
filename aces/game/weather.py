"""Погода и время суток: осадки, туман, ветер, молнии, прожекторы."""
import math
import random
import pygame

from .. import audio
from ..config import FIELD_W, H

TOD_TINT = {
    "dawn": ((255, 214, 200), (255, 150, 120, 26)),
    "sunset": ((255, 196, 150), (255, 120, 60, 30)),
    "night": ((74, 78, 124), None),
}


class Weather:
    def __init__(self, world, kind, tod):
        self.w = world
        self.kind = kind
        self.tod = tod
        self.t = 0.0
        self.wind = 0.0
        self.lightning = 0.0
        self.next_bolt = random.uniform(5, 9)
        self.parts = []
        n = {"rain": 140, "storm": 190, "snow": 110, "sand": 150}.get(kind, 0)
        for _ in range(n):
            self.parts.append([random.uniform(0, FIELD_W), random.uniform(0, H), random.uniform(0.6, 1.0)])
        self.fog = None
        if kind in ("fog", "sand"):
            self.fog = self._fog_surface((196, 202, 210) if kind == "fog" else (206, 172, 116),
                                         0.45 if world.lo.vision else 1.0)
        self.tint_over = None
        if tod in TOD_TINT and TOD_TINT[tod][1]:
            ov = pygame.Surface((FIELD_W, H), pygame.SRCALPHA)
            ov.fill(TOD_TINT[tod][1])
            self.tint_over = ov
        self.night = tod == "night"
        self.lights = []  # прожекторы: [x, wy, phase, speed]
        if self.night:
            L = world.terrain.length
            wy = 260
            while wy < L - 400:
                self.lights.append([random.uniform(20, FIELD_W - 20), wy, random.uniform(0, 6), random.uniform(0.5, 0.9)])
                wy += random.randint(200, 320)
        self.player_lit = False
        self.dark = None
        if self.night:
            self.dark = self._darkness(0.62 if not world.lo.vision else 0.35)

    @staticmethod
    def apply_terrain(surface, tod):
        if tod in TOD_TINT:
            surface.fill(TOD_TINT[tod][0], special_flags=pygame.BLEND_MULT)

    def _fog_surface(self, col, k):
        s = pygame.Surface((FIELD_W, H), pygame.SRCALPHA)
        for y in range(H):
            t = 1 - y / (H * 0.8)
            a = int(max(0.0, min(1.0, t)) ** 1.3 * 215 * k)
            s.fill((*col, a), (0, y, FIELD_W, 1))
        return s

    def _darkness(self, k):
        s = pygame.Surface((FIELD_W, H), pygame.SRCALPHA)
        for y in range(H):
            t = 1 - y / H
            s.fill((8, 10, 26, int((90 + 70 * t) * k)), (0, y, FIELD_W, 1))
        return s

    # --- модификаторы для врагов ---
    def aim_noise(self):
        n = 0.0
        if self.kind in ("fog", "sand"):
            n += 0.05
        if self.kind in ("rain", "storm", "snow"):
            n += 0.025
        if self.night and not self.player_lit:
            n += 0.08
        return n

    def fire_mult(self):
        if self.night and self.player_lit:
            return 1.4
        if self.night:
            return 0.85
        return 1.0

    def update(self, dt):
        w = self.w
        self.t += dt
        if self.kind in ("storm", "sand"):
            self.wind = math.sin(self.t * 0.23) * 26 + math.sin(self.t * 0.71) * 8
        sv = w.scroll_v
        for p in self.parts:
            if self.kind in ("rain", "storm"):
                p[0] += (self.wind * 2 - 40) * dt
                p[1] += (380 + sv) * p[2] * dt
            elif self.kind == "snow":
                p[0] += (math.sin(self.t + p[2] * 9) * 14 + self.wind) * dt
                p[1] += (40 + sv * 1.5) * p[2] * dt
            elif self.kind == "sand":
                p[0] += (self.wind * 6 + 90) * p[2] * dt
                p[1] += (60 + sv) * p[2] * dt
            if p[1] > H:
                p[1] -= H + 10
                p[0] = random.uniform(-20, FIELD_W + 20)
            if p[0] < -30:
                p[0] += FIELD_W + 40
            elif p[0] > FIELD_W + 30:
                p[0] -= FIELD_W + 40
        if self.kind == "storm":
            self.next_bolt -= dt
            if self.next_bolt <= 0:
                self.next_bolt = random.uniform(6, 12)
                self.lightning = 0.18
                w.later(0.4, lambda: audio.play("big_boom", 0.35))
            if self.lightning > 0:
                self.lightning -= dt
        # прожекторы
        self.player_lit = False
        if self.night and w.player.alive:
            p = w.player
            for L in self.lights:
                y = w.sy(L[1])
                if -200 < y < H + 200:
                    ang = -math.pi / 2 + math.sin(self.t * L[3] + L[2]) * 0.9
                    dx, dy = p.x - L[0], p.y - y
                    d = math.hypot(dx, dy)
                    if 10 < d < 260:
                        da = abs((math.atan2(dy, dx) - ang + math.pi) % (math.pi * 2) - math.pi)
                        if da < 0.13 and random.random() >= w.lo.beam_resist:
                            self.player_lit = True

    def player_drift(self):
        return self.wind * 0.6

    def draw_ground(self, s):
        if self.night:
            s.blit(self.dark, (0, 0))
            w = self.w
            beams = pygame.Surface((FIELD_W, H), pygame.SRCALPHA)
            for L in self.lights:
                y = w.sy(L[1])
                if not -200 < y < H + 200:
                    continue
                ang = -math.pi / 2 + math.sin(self.t * L[3] + L[2]) * 0.9
                pts = [(L[0], y)]
                for a in (ang - 0.12, ang + 0.12):
                    pts.append((L[0] + math.cos(a) * 280, y + math.sin(a) * 280))
                pygame.draw.polygon(beams, (230, 230, 190, 38), pts)
                pygame.draw.circle(beams, (255, 255, 220, 140), (int(L[0]), int(y)), 3)
            s.blit(beams, (0, 0))

    def draw_fog(self, s):
        if self.fog is not None:
            s.blit(self.fog, (0, 0))

    def draw_top(self, s):
        k = self.kind
        if k in ("rain", "storm"):
            dx = int(self.wind * 0.05) - 2
            for x, y, z in self.parts:
                c = (170, 186, 210) if z > 0.8 else (130, 146, 170)
                pygame.draw.line(s, c, (int(x), int(y)), (int(x + dx), int(y + 6 * z)))
        elif k == "snow":
            for x, y, z in self.parts:
                s.fill((240, 244, 250) if z > 0.8 else (200, 206, 216), (int(x), int(y), 2 if z > 0.85 else 1, 2 if z > 0.85 else 1))
        elif k == "sand":
            for x, y, z in self.parts:
                s.fill((220, 190, 130), (int(x), int(y), int(3 + 4 * z), 1))
        if self.tint_over is not None:
            s.blit(self.tint_over, (0, 0))
        if self.lightning > 0:
            ov = pygame.Surface((FIELD_W, H), pygame.SRCALPHA)
            ov.fill((235, 240, 255, int(160 * self.lightning / 0.18)))
            s.blit(ov, (0, 0))
        if self.night and self.player_lit and int(self.t * 8) % 2:
            from .. import font
            font.FONT.draw(s, "ВАС ЗАСВЕТИЛИ!", FIELD_W // 2, H - 40, (255, 240, 150), align="center")
