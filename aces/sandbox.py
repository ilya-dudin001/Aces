"""Режим «Песочница»: отдельная карьера с практически бесконечными монетами.

Правила:
  * свой файл сохранения (sandbox.json), карьера не затрагивается;
  * старт: 999 999 999 999 монет, один стартовый самолёт, пилот 1-го уровня;
  * все самолёты, улучшения, детали (включая легендарные), окраски открыты —
    но всё покупается за монеты;
  * все главы и миссии кампании доступны в любом порядке;
  * можно покупать трофейные ящики и нанимать пилотов высших рангов;
  * опыт, звёзды, достижения и награды начисляются — внутри песочницы.
"""

START_COINS = 999_999_999_999

# Цены того, что в карьере не продаётся за монеты
LEGENDARY_PRICE = 120_000          # легендарная деталь (в карьере — только из ящиков и за достижения)
SKIN_PRICE = 25_000                # окраска за звёзды или достижение
CRATE_PRICE = 15_000               # один трофейный ящик

# Наём пилотов: ранг -> уровень пилота и цена
PILOT_RANKS = [
    dict(id="sgt", name="Сержант", level=10, price=150_000),
    dict(id="lt", name="Лейтенант", level=20, price=600_000),
    dict(id="cpt", name="Капитан", level=30, price=1_500_000),
    dict(id="ace", name="Ас", level=40, price=4_000_000),
]


def active(save):
    return bool(save.d.get("sandbox"))


def part_price(save, part):
    """Цена детали с учётом песочницы (0 — не продаётся)."""
    if part["price"] > 0:
        return part["price"]
    return LEGENDARY_PRICE if active(save) else 0


def part_for_sale(save, part):
    if active(save):
        return True
    return part["price"] > 0 and save.missions_done() >= part["unlock"]


def skin_price(sk):
    kind = sk["unlock"][0]
    return sk["unlock"][1] if kind == "coins" else SKIN_PRICE


def xp_for(level):
    """Суммарный опыт, при котором пилот достигает уровня level."""
    from .pilot_data import xp_for_level
    return sum(xp_for_level(lv) for lv in range(1, level))


def hire(save, rank):
    """Нанимает пилота ранга: уровень поднимается, навыки сохраняются. -> текст или None."""
    if save.pilot_level() >= rank["level"]:
        return None
    if not save.spend(rank["price"]):
        return None
    save.d["pilot"]["xp"] = max(save.d["pilot"]["xp"], xp_for(rank["level"]))
    return f"{rank['name'].upper()}: ПИЛОТ {rank['level']} УРОВНЯ"
