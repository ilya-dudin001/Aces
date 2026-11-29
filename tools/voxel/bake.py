"""«Печь» воксельных ассетов.

  python -m tools.voxel.bake [каталог] [--planes | --props | --terrain | --data | --mission=ID[,ID…] | --mission=playable]

Без флагов печёт всё (миссия по умолчанию — 1-3). Каталог по умолчанию — godot/assets/voxel/:
  planes/<id>.glb        — все самолёты игрока, противника, союзники; винты отдельными узлами;
  planes/<id>__parts.glb — те же самолёты, разрезанные на части (фюзеляж, крылья, хвост) для гибели;
  props/<имя>.glb        — деревья, дома, церковь, мост, укрепления, техника, радар;
  props/<имя>__shadow.glb — грубые копии деревьев и кустов только для теней;
  props/crater_*.glb, props/cloud_*.glb — воронки и облака для эффектов боя;
  normandy_test.glb      — один кусок миссии 1-3 со всеми объектами (сцена style_test);
  missions/<id>/         — миссия целиком: chunk_NNN.glb + level.json (см. terrain3d.bake_mission);
                           --mission=playable — все миссии, которые бой в 3D уже умеет;
  game.json              — данные игры для меню, ангара и кампании (см. game_data.py).
"""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from aces.gfx import plane_specs as S  # noqa: E402

from . import gltf, mesher, planes3d, props  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_OUT = os.path.join(ROOT, "godot", "assets", "voxel")


def to_gl(p):
    """Мировые (x, y вперёд, z вверх) → glTF (X, Y вверх, −Z вперёд)."""
    return (p[0], p[2], -p[1])


def plane_scene(pid, spec):
    """(модель самолёта, его части для разваливания)."""
    g, prs = planes3d.build(spec)
    sc = gltf.Scene()
    root = sc.add_node(pid, sc.add_mesh(pid, mesher.build_all(g)))
    for name, pg, hub in prs:
        sc.add_node(name, sc.add_mesh(name, mesher.build_all(pg)), translation=to_gl(hub), parent=root)
    parts = gltf.Scene()
    proot = parts.add_node(pid + "_parts")
    for name, pg, c in planes3d.split_parts(g):
        parts.add_node(name, parts.add_mesh(name, mesher.build_all(pg)), translation=to_gl(c), parent=proot)
    return sc, parts


def model_scene(name, grid):
    sc = gltf.Scene()
    sc.add_node(name, sc.add_mesh(name, mesher.build_all(grid)))
    return sc


PROP_MODELS = {
    **{f"tree_{i}": (lambda i=i: props.tree(100 + i)) for i in range(6)},
    **{f"tree_dark_{i}": (lambda i=i: props.tree(200 + i, dark=True)) for i in range(4)},
    **{f"bush_{i}": (lambda i=i: props.bush(300 + i)) for i in range(3)},
    **{f"house_{i}": (lambda i=i: props.house(400 + i)) for i in range(6)},
    "barn": lambda: props.barn(1),
    "church": lambda: props.church(1),
    "bridge": lambda: props.bridge(40),
    "sandbags": lambda: props.sandbag_ring(),
    "flak38": props.flak38,
    "panzer4": props.panzer4,
    "radar": props.radar,
    "truck": props.truck,
    "halftrack": props.halftrack,
    "bunker": props.bunker,
    "crater_s": lambda: props.crater(4.0, 1),
    "crater_m": lambda: props.crater(7.0, 2),
    **{f"cloud_{i}": (lambda i=i: props.cloud(500 + i, 0.8 + 0.25 * i)) for i in range(4)},
}


def main(out=DEFAULT_OUT, only=None):
    t0 = time.time()
    os.makedirs(os.path.join(out, "planes"), exist_ok=True)
    os.makedirs(os.path.join(out, "props"), exist_ok=True)
    if only in (None, "planes"):
        for group in (S.PLAYER, S.ENEMY, S.ALLY):
            for pid, spec in group.items():
                sc, parts = plane_scene(pid, spec)
                sc.write(os.path.join(out, "planes", pid + ".glb"))
                parts.write(os.path.join(out, "planes", pid + "__parts.glb"))
        print(f"самолёты: {time.time() - t0:.1f} с")
    if only in (None, "props"):
        for name, fn in PROP_MODELS.items():
            g = fn()
            model_scene(name, g).write(os.path.join(out, "props", name + ".glb"))
            if name.startswith(("tree", "bush")):      # их тысячи: тень — от грубой копии
                model_scene(name + "__shadow", props.shadow_proxy(g)).write(
                    os.path.join(out, "props", name + "__shadow.glb"))
        print(f"объекты: {time.time() - t0:.1f} с")
    if only in (None, "terrain"):
        from . import terrain3d
        terrain3d.bake_normandy_test(os.path.join(out, "normandy_test.glb"))
        print(f"местность: {time.time() - t0:.1f} с")
    if only in (None, "data"):
        from . import game_data
        game_data.bake(os.path.join(out, "game.json"))
    if only is None or only.startswith("mission"):
        from . import terrain3d, game_data
        ids = only.split("=", 1)[1].split(",") if only and "=" in only else ["1-3"]
        if ids == ["playable"]:
            ids = game_data.playable_ids()
        for mid in ids:
            terrain3d.bake_mission(mid, os.path.join(out, "missions", mid))
        print(f"миссии: {time.time() - t0:.1f} с")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(args[0] if args and not args[0].startswith("--") else DEFAULT_OUT,
         next((a[2:] for a in args if a.startswith("--")), None))
