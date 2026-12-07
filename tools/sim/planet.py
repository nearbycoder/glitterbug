"""Pompom's plots: the same level-5 icosphere the game builds (World/Planet.cs:17, 10,242 plots), station
directions (World/Planet.cs:31-33), the cleared station grounds (World/World.cs:182-189) and the cannons
(World/World.cs:148)."""
from __future__ import annotations

import math

import numpy as np


def icosphere(level: int):
    t = (1 + 5 ** 0.5) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t), (0, 1, -t),
         (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    verts = [np.array(p, float) / np.linalg.norm(p) for p in v]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
             (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
             (8, 6, 7), (9, 8, 1)]
    for _ in range(level):
        cache = {}

        def mid(a, b):
            key = (a, b) if a < b else (b, a)
            if key not in cache:
                m = verts[a] + verts[b]
                verts.append(m / np.linalg.norm(m))
                cache[key] = len(verts) - 1
            return cache[key]

        nf = []
        for a, b, c in faces:
            ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
            nf += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = nf
    V = np.array(verts)
    nb = [set() for _ in range(len(V))]
    for a, b, c in faces:
        nb[a].update((b, c))
        nb[b].update((a, c))
        nb[c].update((a, b))
    return V, [sorted(s) for s in nb]


def rot_z(deg):
    a = math.radians(deg)
    return np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])


def rot_y(deg):
    # Unity is left-handed; the sign of the angle doesn't matter for spacing, only the axis does
    a = math.radians(deg)
    return np.array([[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]])


def station_dirs(as_coded: bool):
    """World/Planet.cs:31-33. As written, Quaternion.Euler(0,0,100) * Quaternion.Euler(0,120,0) * Vector3.up rotates
    `up` about Y first (a no-op), so WEST, SOUTH and EAST all land on the same spot. `as_coded=False` gives the intended
    layout (three stations 120 degrees apart, 100 degrees from Base)."""
    up = np.array([0.0, 1.0, 0.0])
    w = rot_z(100) @ up
    if as_coded:
        s = rot_z(100) @ (rot_y(120) @ up)
        e = rot_z(100) @ (rot_y(240) @ up)
    else:
        s = rot_y(120) @ w
        e = rot_y(240) @ w
    return np.array([up, w, s, e])


def offset(d, metres, R, toward=None):
    """A ground point `metres` from direction d (World.cs Offset, bearing 0 = toward planet north)."""
    d = d / np.linalg.norm(d)
    n = np.array([0.0, 1.0, 0.0]) - d * d[1]
    if np.linalg.norm(n) < 1e-4:
        n = np.array([0.0, 0.0, 1.0]) - d * d[2]
    n /= np.linalg.norm(n)
    a = metres / R
    p = d * math.cos(a) + n * math.sin(a)
    return p / np.linalg.norm(p)


class Planet:
    def __init__(self, R: float, base_clear: float, cannon_off_base: float, cannon_off: float, stations_as_coded=False,
                 seed=777, balloons=120, wrecks=24):
        self.R = R
        self.dir, self.nb = icosphere(5)
        self.n = len(self.dir)
        self.nbarr = np.array([(nb + [nb[0]] * 6)[:6] for nb in self.nb], dtype=np.int32)  # pentagons padded
        self.area = 4 * math.pi * R * R / self.n
        self.st = station_dirs(stations_as_coded)
        self.cannon = np.array([offset(d, cannon_off_base if i == 0 else cannon_off, R) for i, d in enumerate(self.st)])
        self.reserved = np.zeros(self.n, bool)
        for d in self.st:
            self.reserved |= self.arc_from(d) < base_clear
        # per-station plot order by distance from its cannon (the player works outward from a cannon)
        self.cannon_dist = np.array([self.arc_from(c) for c in self.cannon])
        self.order = [np.argsort(dd) for dd in self.cannon_dist]
        rng = np.random.default_rng(seed)
        def rand_dirs(k):
            x = rng.normal(size=(k, 3))
            return x / np.linalg.norm(x, axis=1, keepdims=True)
        self.balloon_plot = np.array([int(np.argmax(self.dir @ d)) for d in rand_dirs(balloons)])
        self.wreck_plot = np.array([int(np.argmax(self.dir @ d)) for d in rand_dirs(wrecks)])
        self._ring_cache = {}

    def arc_from(self, d):
        return np.arccos(np.clip(self.dir @ d, -1, 1)) * self.R

    def arc(self, i, j):
        return math.acos(max(-1.0, min(1.0, float(self.dir[i] @ self.dir[j])))) * self.R

    def rings(self, home: int, k: int):
        """Plots within k hex rings of `home`, nearest first (Bots.NearDirty walks rings breadth first)."""
        key = (home, k)
        if key not in self._ring_cache:
            out, seen, ring = [], {home}, [home]
            for _ in range(k + 1):
                out.append(ring)
                nxt = []
                for i in ring:
                    for j in self.nb[i]:
                        if j not in seen:
                            seen.add(j)
                            nxt.append(j)
                ring = nxt
            self._ring_cache[key] = np.array([i for r in out for i in r], dtype=np.int32)
        return self._ring_cache[key]

    def ring_radius(self, k: int) -> float:
        """Arc radius holding as many plots as k hex rings (3k^2+3k+1), for quick 'how much dirt is near here' scans."""
        return math.sqrt((3 * k * k + 3 * k + 1) * self.area / math.pi)


def hex_mow_path(area: float, lane: float, margin: float = .15) -> float:
    """Length of the lawnmower path Bots.Mow (World/Bots.cs:119-150) lays over a plot of this area: stripes `lane`
    apart along the plot's east axis, inset by .15 m, plus the hop between stripes. Averaged over hex orientations."""
    rc = math.sqrt(area / (1.5 * math.sqrt(3)))  # circumradius of a regular hexagon
    s = rc * 1.04  # Planet.cs:203 scale = max corner * 1.04
    tot = []
    for rot in np.linspace(0, math.pi / 3, 7)[:-1]:
        corners = [(rc * math.cos(rot + i * math.pi / 3), rc * math.sin(rot + i * math.pi / 3)) for i in range(6)]
        L, v, rows = 0.0, -s + lane * .5, 0
        while v < s:
            xs = []
            for i in range(6):
                (ax, ay), (bx, by) = corners[i], corners[(i + 1) % 6]
                if (ay - v) * (by - v) > 0 or abs(ay - by) < 1e-9:
                    continue
                xs.append(ax + (v - ay) / (by - ay) * (bx - ax))
            if len(xs) >= 2 and max(xs) - min(xs) > 2 * margin:
                L += max(xs) - min(xs) - 2 * margin
                rows += 1
            v += lane
        tot.append(L + max(0, rows - 1) * lane * 1.2)
    return float(np.mean(tot))
