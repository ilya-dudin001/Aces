"""Минимальная запись .glb (glTF 2.0, бинарный) без внешних зависимостей.

Цвет хранится в вершинах (COLOR_0, линейный). Материалы: обычный,
светящийся, стекло и вода (полупрозрачные).
"""
import json
import struct

import numpy as np

from .vox import SOLID, GLASS, EMISSIVE, WATER

MATERIALS = {
    SOLID: dict(name="voxel", pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0.0,
                                                          roughnessFactor=0.9)),
    EMISSIVE: dict(name="voxel_emissive", emissiveFactor=[1.0, 0.8, 0.4],
                   pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 1], metallicFactor=0.0,
                                             roughnessFactor=0.9)),
    GLASS: dict(name="voxel_glass", alphaMode="BLEND",
                pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 0.72], metallicFactor=0.2,
                                          roughnessFactor=0.15)),
    WATER: dict(name="voxel_water", alphaMode="BLEND",
                pbrMetallicRoughness=dict(baseColorFactor=[1, 1, 1, 0.78], metallicFactor=0.0,
                                          roughnessFactor=0.25)),
}
MAT_ORDER = [SOLID, EMISSIVE, GLASS, WATER]


class Scene:
    def __init__(self):
        self.meshes = []      # [(name, {kind: arrays})]
        self.nodes = []       # dict(name, mesh, translation, rotation, scale, children)
        self.roots = []

    def add_mesh(self, name, prims):
        self.meshes.append((name, prims))
        return len(self.meshes) - 1

    def add_node(self, name, mesh=None, translation=None, rotation=None, scale=None, parent=None):
        node = dict(name=name)
        if mesh is not None:
            node["mesh"] = mesh
        if translation is not None:
            node["translation"] = [float(x) for x in translation]
        if rotation is not None:
            node["rotation"] = [float(x) for x in rotation]
        if scale is not None:
            node["scale"] = [float(x) for x in scale]
        self.nodes.append(node)
        i = len(self.nodes) - 1
        if parent is None:
            self.roots.append(i)
        else:
            self.nodes[parent].setdefault("children", []).append(i)
        return i

    def write(self, path):
        buf = bytearray()
        views, accessors = [], []

        def add_view(data, target=None):
            while len(buf) % 4:
                buf.append(0)
            off = len(buf)
            buf.extend(data)
            v = dict(buffer=0, byteOffset=off, byteLength=len(data))
            if target:
                v["target"] = target
            views.append(v)
            return len(views) - 1

        def add_acc(arr, typ, comp, target, minmax=False, normalized=False):
            view = add_view(arr.tobytes(), target)
            a = dict(bufferView=view, componentType=comp, count=int(arr.shape[0]), type=typ)
            if normalized:
                a["normalized"] = True
            if minmax:
                a["min"] = [float(x) for x in arr.min(0)]
                a["max"] = [float(x) for x in arr.max(0)]
            accessors.append(a)
            return len(accessors) - 1

        used = []
        mat_index = {}
        gl_meshes = []
        for name, prims in self.meshes:
            plist = []
            for kind in MAT_ORDER:
                if kind not in prims:
                    continue
                pos, nor, col, idx = prims[kind]
                if kind not in mat_index:
                    mat_index[kind] = len(used)
                    used.append(MATERIALS[kind])
                p = add_acc(np.ascontiguousarray(pos, np.float32), "VEC3", 5126, 34962, True)
                n = add_acc(np.ascontiguousarray(nor, np.float32), "VEC3", 5126, 34962)
                # цвет: VEC4 unsigned short normalized (8 байт вместо 12, без потери в тёмных тонах)
                c16 = np.empty((len(col), 4), np.uint16)
                c16[:, :3] = np.round(np.clip(col, 0, 1) * 65535)
                c16[:, 3] = 65535
                c = add_acc(c16, "VEC4", 5123, 34962, normalized=True)
                if len(pos) < 65536:
                    i = add_acc(np.ascontiguousarray(idx, np.uint16), "SCALAR", 5123, 34963)
                else:
                    i = add_acc(np.ascontiguousarray(idx, np.uint32), "SCALAR", 5125, 34963)
                plist.append(dict(attributes=dict(POSITION=p, NORMAL=n, COLOR_0=c), indices=i,
                                  material=mat_index[kind]))
            gl_meshes.append(dict(name=name, primitives=plist))
        while len(buf) % 4:
            buf.append(0)
        doc = dict(asset=dict(version="2.0", generator="aces voxel baker"),
                   scene=0, scenes=[dict(nodes=self.roots)], nodes=self.nodes, meshes=gl_meshes,
                   materials=used, accessors=accessors, bufferViews=views,
                   buffers=[dict(byteLength=len(buf))])
        js = json.dumps(doc, separators=(",", ":")).encode("utf-8")
        while len(js) % 4:
            js += b" "
        out = bytearray()
        total = 12 + 8 + len(js) + 8 + len(buf)
        out += struct.pack("<III", 0x46546C67, 2, total)
        out += struct.pack("<II", len(js), 0x4E4F534A) + js
        out += struct.pack("<II", len(buf), 0x004E4942) + buf
        with open(path, "wb") as f:
            f.write(out)
        return total


def yaw_quat(deg):
    """Поворот вокруг оси Y (вверх) на deg градусов."""
    import math
    h = math.radians(deg) / 2
    return [0.0, math.sin(h), 0.0, math.cos(h)]
