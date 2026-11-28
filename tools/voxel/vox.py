"""Воксельная сетка: индексы палитры в массиве (x, y, z) + материалы.

Оси сетки: x — вправо, y — вперёд по полёту (y растёт к носу/концу уровня),
z — вверх. При экспорте в glTF (Y вверх, «вперёд» = −Z) ось y сетки
переходит в −Z.
"""
import numpy as np

SOLID, GLASS, EMISSIVE, WATER = "solid", "glass", "emissive", "water"


class Palette:
    """Цвета (sRGB 0..255) и тип материала для каждого индекса. Индекс 0 — пусто."""

    def __init__(self):
        self.colors = [(0, 0, 0)]
        self.kinds = [None]
        self._idx = {}

    def get(self, color, kind=SOLID):
        key = (tuple(int(max(0, min(255, c))) for c in color), kind)
        i = self._idx.get(key)
        if i is None:
            i = len(self.colors)
            self.colors.append(key[0])
            self.kinds.append(kind)
            self._idx[key] = i
        return i


class Grid:
    def __init__(self, nx, ny, nz, size=1.0, origin=(0.0, 0.0, 0.0), palette=None):
        self.v = np.zeros((nx, ny, nz), dtype=np.int32)
        self.size = size          # длина ребра вокселя в мировых единицах
        self.origin = origin      # мировая точка, соответствующая углу (0,0,0) сетки
        self.pal = palette or Palette()

    @property
    def shape(self):
        return self.v.shape

    def inside(self, x, y, z):
        nx, ny, nz = self.v.shape
        return 0 <= x < nx and 0 <= y < ny and 0 <= z < nz

    def set(self, x, y, z, color, kind=SOLID):
        if self.inside(x, y, z):
            self.v[x, y, z] = self.pal.get(color, kind)

    def box(self, x0, y0, z0, x1, y1, z1, color, kind=SOLID):
        """Заполняет [x0,x1)×[y0,y1)×[z0,z1)."""
        nx, ny, nz = self.v.shape
        x0, y0, z0 = max(0, x0), max(0, y0), max(0, z0)
        x1, y1, z1 = min(nx, x1), min(ny, y1), min(nz, z1)
        if x0 < x1 and y0 < y1 and z0 < z1:
            self.v[x0:x1, y0:y1, z0:z1] = self.pal.get(color, kind)

    def kind_mask(self, kinds):
        """Булева маска вокселей, чей материал входит в kinds."""
        lut = np.array([k in kinds for k in self.pal.kinds], dtype=bool)
        return lut[self.v]

    def trim(self):
        """Обрезает пустые поля, сдвигая origin. Возвращает self."""
        occ = np.argwhere(self.v > 0)
        if len(occ) == 0:
            return self
        lo, hi = occ.min(0), occ.max(0) + 1
        self.v = self.v[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]].copy()
        ox, oy, oz = self.origin
        s = self.size
        self.origin = (ox + lo[0] * s, oy + lo[1] * s, oz + lo[2] * s)
        return self


def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
