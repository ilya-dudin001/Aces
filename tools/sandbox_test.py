"""Функциональный тест режима песочницы (без окна, во временном каталоге сохранений).

python tools/sandbox_test.py [каталог_скриншотов]
"""
import os
import sys
import json
import tempfile

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
os.environ["APPDATA"] = os.environ.get("ACES_TEST_APPDATA") or tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pygame  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else None


def shot(app, sc, name):
    if not OUT:
        return
    sc.update(1 / 60, app.inp)
    sc.draw(app.canvas)
    pygame.image.save(pygame.transform.scale(app.canvas, (1280, 720)), os.path.join(OUT, name + ".png"))


def main():
    from aces.app import App
    from aces import sandbox as SB, campaign_data as C, data, parts_data as PD, progress, skins_data
    from aces.scenes.menu import MainMenu
    from aces.scenes.hangar import HangarScene, SkinsScene
    from aces.scenes.equipment import EquipmentScene
    from aces.scenes.sandbox_shop import SandboxShopScene
    ok = True

    def check(cond, msg):
        nonlocal ok
        print(("OK   " if cond else "FAIL ") + msg)
        ok &= bool(cond)

    app = App()
    app.loading()
    career_coins = app.save.coins
    m = MainMenu(app)
    check(any(it[1] == "sandbox" for it in m.menu.items), "в меню карьеры есть «Песочница»")
    check(not C.mission_unlocked(app.save, "5-5"), "в карьере 5-5 закрыта")

    app.set_mode(True)
    sv = app.save
    check(app.in_sandbox and sv.d.get("sandbox"), "профиль песочницы активен")
    check(sv.coins == SB.START_COINS, f"стартовые монеты {sv.coins:,}")
    check(sv.d["planes"] == ["hurricane"] and sv.pilot_level() == 1, "старт: 1 самолёт, пилот 1 уровня")
    check(os.path.basename(sv.path) == "sandbox.json", "отдельный файл сохранения")
    check(sv.d["settings"] is app.career.d["settings"], "настройки общие с карьерой")
    m = MainMenu(app)
    keys = [it[1] for it in m.menu.items]
    check("shop" in keys and "career" in keys, "в меню песочницы есть «Снабжение» и «В карьеру»")
    check(all(C.mission_unlocked(sv, mm["id"]) for mm in C.MISSIONS), "все 27 миссий открыты")
    check(all(C.chapter_unlocked(sv, c["id"]) for c in C.CHAPTERS), "все главы открыты")

    # самолёты: доступны, но покупаются
    h = HangarScene(app)
    top = max(data.PLANES, key=lambda p: p["unlock"])
    check(h.unlocked(top) and not sv.owns(top["id"]), f"{top['short']} доступен к покупке, но не куплен")
    h.sel = data.PLANES.index(top)
    before = sv.coins
    h.action()
    check(sv.owns(top["id"]) and sv.coins == before - top["price"], f"куплен {top['short']} за {top['price']}")

    # детали: легендарные продаются
    leg = next(p for p in PD.PARTS if p["rarity"] == "L")
    e = EquipmentScene(app)
    check(e.available(leg) and e.price(leg) == SB.LEGENDARY_PRICE, "легендарная деталь продаётся")
    e.cat = [c["id"] for c in PD.CATEGORIES].index(leg["cat"])
    e.sel = e.parts().index(leg)
    before = sv.coins
    e.act("buy")
    check(sv.owns_part(leg["id"]) and sv.coins == before - SB.LEGENDARY_PRICE, f"куплена «{leg['name']}»")
    shot(app, e, "sb_equipment")

    # окраски: любая — за монеты
    pid, sk = next((p, s) for p, lst in skins_data.SKINS.items() for s in lst if s["unlock"][0] == "ach")
    sv.d["planes"].append(pid) if not sv.owns(pid) else None
    sc = SkinsScene(app, pid)
    sc.sel = sc.skins.index(sk)
    check(sc.unlock(sk)[0] == "coins", f"окраска за достижение «{sk['name']}» продаётся")
    sc.act()
    check(sv.skin_owned(pid, sk["id"]), "окраска куплена")

    # снабжение: ящики и наём пилота
    shop = SandboxShopScene(app)
    before = sv.coins
    shop.act("crate10")
    check(sv.coins == before - SB.CRATE_PRICE * 10 and len(shop.log) == 10, "открыто 10 трофейных ящиков")
    shop.act("hire:ace")
    check(sv.pilot_level() == 40 and sv.perk_points() == 39, "нанят пилот-ас: 40 уровень, 39 очков навыков")
    shop.act("hire:sgt")
    check(sv.pilot_level() == 40, "наём младшего ранга не понижает уровень")
    shot(app, shop, "sb_shop")
    shot(app, MainMenu(app, 6), "sb_menu")
    shot(app, HangarScene(app), "sb_hangar")

    # награды за бой — внутри песочницы
    res = dict(mission="5-5", victory=True, score=50000, coins=3000, reward=7000, kills=40, stars=3,
               crates=0, stats=dict(air=30, ground=10, kills=40))
    progress.apply_result(sv, res)
    check(sv.stars("5-5") == 3, "звёзды записаны в песочнице")
    app.set_mode(False)
    check(not app.in_sandbox and app.save.coins == career_coins, "карьера: монеты не изменились")
    check(app.save.stars("5-5") == 0 and "sandbox" not in app.save.d, "карьера: прогресс не затронут")
    with open(os.path.join(os.environ["APPDATA"], "AcesOfTheSky1944", "sandbox.json"), encoding="utf-8") as f:
        d = json.load(f)
    check(d["sandbox"] and d["missions"]["5-5"]["stars"] == 3, "песочница сохранена на диск")
    app.set_mode(True)
    check(app.save.owns(top["id"]) and app.save.pilot_level() == 40, "повторный вход: покупки на месте")
    print("ИТОГ:", "ВСЁ OK" if ok else "ЕСТЬ ОШИБКИ")
    sys.exit(0 if ok else 1)


main()
