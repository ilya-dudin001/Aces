# Каталог ресурсов

Все ресурсы процедурные; генерируются при загрузке (`assets.load`) или лениво с кэшем.
Превью: `python tools/sheet.py planes|vfx OUT.png [масштаб]`.

## Авиация (`gfx/planes.py`, описания — `gfx/plane_specs.py`)
| Набор | Состав | Кадры |
|---|---|---|
| Игрок, 12 | Hurricane, P-40, Як-3, Spitfire, Ил-2, P-47, P-38, Ла-7, P-51, Mosquito, Tempest, Meteor | крен −1/0/+1 × 4 кадра винта, белая вспышка, тень |
| Окраски | 27 ливрей из `skins_data.py` | рендер по запросу |
| Противник, 11 | Bf 109, Fw 190, Bf 110, Ju 87, Me 262, Me 163, He 111, Ju 88, Fw 189, «Фау-1», Ju 52 | как у игрока, ориентированы носом вниз |
| Театральные окраски | пустыня, зима, ночь | автоматически для всех, кроме реактивных и «Фау» |
| Союзники, 2 | B-17, B-25 | — |
| Воздушные боссы, 4 | BV 238, Ju 390, Ho 229, Me 323 | 1 кадр крена × 4 кадра винтов |
| LOD для интерфейса | любой самолёт игрока ×1…×5 | `assets.plane_lod(pid, skin, k)` |

## Наземная техника и постройки (`gfx/ground.py`, общий проход `polish`)
Танк, «Тигр» (корпус × 2 кадра гусениц + башня), грузовик, полугусеничный тягач,
зенитка (основание + орудие), бункер (+ орудие), эсминец (+ башни), транспорт, торпедный катер,
линкор (босс), паровоз, вагоны (крытый, платформа, зенитный), дома (4 палитры × 3 театра),
ангар, завод, топливные баки, радар, воронки. Для каждого — версия «сгоревший» (`wrecked`).

## Библиотека эффектов (`gfx/vfx.py` → `assets.vfx`)
| Ключ | Генератор | Варианты / кадры |
|---|---|---|
| `fire_tiny/small/mid/big` | `fireball_frames` | по 3 варианта; 9/12/14/16 кадров |
| `fire_fuel` | `fireball_frames(hot=1.8)` | 2 варианта × 16 кадров |
| `flash_s/m/l` | `flash_sprite` | 3 уровня яркости (аддитивно) |
| `hit`, `muzzle` | `flash_sprite` | 2 уровня |
| `ring_m`, `ring_l` | `ring_frames` | 7 / 8 кадров (аддитивно) |
| `puff_tiny_dark`, `puff_dark`, `puff_grey`, `puff_big`, `puff_light`, `puff_dust`, `puff_steam`, `puff_fire` | `puff_frames` | 3–10 кадров |
| `splash`, `splash_l` | `splash_frames` | 9 / 11 кадров |
| `wake` | `wake_frames` | 6 кадров |
| `scorch_s`, `scorch_l` | `scorch` | декали |
| `glow_y`, `glow_r` | `glow_sprite` | ореолы (аддитивно) |
| `water_glint` | `water_glint_frames` | 8 тайлящихся кадров 96×96 |
| `shots` | `enemy_shot_frames` | e_small / e_mid / e_big × 3 кадра пульса |
| облака | `vfx.cloud`, `vfx.cloud_shadow` | 6 размеров + полупрозрачные «высокие» + тени |

## Рантайм-эффекты (`game/vfx.py`)
`Anim`, `Spark`, `Chunk`, `Flash`, `FallingWreck`; функции `explode`, `air_kill`, `impact`,
`water_burst`, `hit`, `muzzle`, `damage_smoke`, `split_sprite`, `surface_at`.

## Интерфейс (`ui.py`)
`panel`, `glass`, `tab`, `lamp`, `rivet`, `button`, `bar`, `pips`, `coins`, `stencil_box`.

## Инструменты (`tools/`)
| Скрипт | Назначение |
|---|---|
| `shots.py OUT [масштаб] [миссии]` | скриншоты меню, ангара, карты и боёв (+ фаза босса) |
| `sheet.py planes\|vfx OUT [масштаб]` | листы-превью ресурсов |
| `vfx_test.py OUT [миссия]` | раскадровка эффектов в реальном бою |
| `perf.py [миссии]` | время кадра (среднее, p95, максимум) |
| `smoke_test.py [миссии]` | регрессионный прогон всех миссий, включая гибель боссов |
