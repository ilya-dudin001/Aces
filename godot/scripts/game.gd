extends Node
## Автозагрузка Game: данные игры, сохранение, правила кампании, характеристики самолёта
## (перенос aces/game/loadout.py) и начисление итогов вылета (перенос aces/progress.py).
##
## Данные — game.json из «печи» (tools/voxel/game_data.py): всё взято из Python-модулей игры.
## Сохранение — того же формата, что save.json Python-версии. Если он есть
## (%APPDATA%\AcesOfTheSky1944\save.json), обе версии пользуются им как общим прогрессом;
## перед первой записью из Godot делается копия save.json.before-godot.

const DATA_PATH := "res://assets/voxel/game.json"

var D: Dictionary = {}
var S: Dictionary = {}
var ok := false
var save_path := "user://save.json"
var mission := "1-3"           # выбранная миссия
var last_result := {}          # итог боя (как World.result)
var last_summary := {}         # итог начислений (как progress.apply_result)
var return_scene := "res://scenes/main_menu.tscn"   # куда вернуться из ангара
var rng := RandomNumberGenerator.new()

var plane_by_id := {}
var mission_by_id := {}
var chapter_by_id := {}
var part_by_id := {}
var perk_by_id := {}
var ach_by_id := {}


func _ready() -> void:
	rng.randomize()
	if not FileAccess.file_exists(DATA_PATH):
		push_error("Нет %s: выполните python -m tools.voxel.bake из корня репозитория" % DATA_PATH)
		return
	D = JSON.parse_string(FileAccess.get_file_as_string(DATA_PATH))
	for p in D["planes"]:
		plane_by_id[p["id"]] = p
	for m in D["campaign"]["missions"]:
		mission_by_id[m["id"]] = m
	for c in D["campaign"]["chapters"]:
		chapter_by_id[int(c["id"])] = c
	for p in D["parts"]["parts"]:
		part_by_id[p["id"]] = p
	for p in D["pilot"]["perks"]:
		perk_by_id[p["id"]] = p
	for a in D["achievements"]:
		ach_by_id[a["id"]] = a
	ok = true
	load_save()


# ======================================================================
# СОХРАНЕНИЕ (save.py)
# ======================================================================
func _python_save_path() -> String:
	var base := OS.get_environment("APPDATA")
	if base == "":
		var home := OS.get_environment("HOME")
		if home == "":
			return ""
		base = home.path_join(".local/share")
	return base.path_join("AcesOfTheSky1944").path_join("save.json")


func load_save() -> void:
	S = (D["save_default"] as Dictionary).duplicate(true)
	var py := _python_save_path()
	if py != "" and DirAccess.dir_exists_absolute(py.get_base_dir()):
		save_path = py
	if not FileAccess.file_exists(save_path):
		return
	var loaded = JSON.parse_string(FileAccess.get_file_as_string(save_path))
	if not (loaded is Dictionary):
		push_warning("Сохранение повреждено, начинаем заново: " + save_path)
		return
	if int(loaded.get("version", 1)) < int(D["save_version"]):
		push_warning("Сохранение старой версии: запустите один раз Python-версию игры, она его обновит")
		return
	for k in loaded:
		if loaded[k] is Dictionary and S.get(k) is Dictionary:
			(S[k] as Dictionary).merge(loaded[k], true)
		else:
			S[k] = loaded[k]


## JSON в Godot читает все числа как float; Python-версии нужны целые там, где они целые.
func _intify(v):
	if v is float and v == floor(v) and abs(v) < 1e15:
		return int(v)
	if v is Dictionary:
		var out := {}
		for k in v:
			out[k] = _intify(v[k])
		return out
	if v is Array:
		var out := []
		for x in v:
			out.append(_intify(x))
		return out
	return v


func write() -> void:
	if save_path != "user://save.json" and FileAccess.file_exists(save_path) \
			and not FileAccess.file_exists(save_path + ".before-godot"):
		DirAccess.copy_absolute(save_path, save_path + ".before-godot")
	var f := FileAccess.open(save_path, FileAccess.WRITE)
	if f == null:
		push_error("Не удалось сохранить: " + save_path)
		return
	f.store_string(JSON.stringify(_intify(S), " "))


func coins() -> int:
	return int(S["coins"])


func add_coins(v: float) -> void:
	S["coins"] = int(S["coins"]) + int(v)
	if v > 0:
		S["stats"]["coins_total"] = int(S["stats"].get("coins_total", 0)) + int(v)


func spend(v: int) -> bool:
	if coins() >= v:
		S["coins"] = coins() - v
		return true
	return false


func owns(pid: String) -> bool:
	return pid in S["planes"]


func selected() -> String:
	return S["selected"]


func difficulty() -> int:
	return int(S["settings"].get("difficulty", 1))


# ======================================================================
# КАМПАНИЯ (campaign_data.py)
# ======================================================================
func stars(mid: String) -> int:
	return int(S["missions"].get(mid, {}).get("stars", 0))


func total_stars() -> int:
	var n := 0
	for m in S["missions"].values():
		n += int(m.get("stars", 0))
	return n


func missions_done() -> int:
	var n := 0
	for m in S["missions"].values():
		if int(m.get("stars", 0)) > 0:
			n += 1
	return n


func chapter_final(cid: int) -> String:
	var ms: Array = chapter_by_id[cid]["missions"]
	return ms[ms.size() - 1]


func chapter_unlocked(cid: int) -> bool:
	return cid == 1 or stars(chapter_final(cid - 1)) > 0


func mission_unlocked(mid: String) -> bool:
	var m: Dictionary = mission_by_id[mid]
	if not chapter_unlocked(int(m["chapter"])):
		return false
	var req: Array = m["req"]
	if req.is_empty():
		return true
	for r in req:
		if stars(r) > 0:
			return true
	return false


func chapter_stars(cid: int) -> int:
	var n := 0
	for mid in chapter_by_id[cid]["missions"]:
		n += stars(mid)
	return n


func chapters_done() -> int:
	var n := 0
	for c in D["campaign"]["chapters"]:
		if stars(chapter_final(int(c["id"]))) > 0:
			n += 1
	return n


## Есть ли запечённая 3D-миссия.
func mission_baked(mid: String) -> bool:
	return FileAccess.file_exists("res://assets/voxel/missions/%s/level.json" % mid)


# ======================================================================
# ПИЛОТ (pilot_data.py)
# ======================================================================
func xp_for_level(lv: int) -> int:
	return int(D["pilot"]["xp_base"]) + int(D["pilot"]["xp_step"]) * lv


## [уровень, опыт внутри уровня, нужно до следующего]
func level_from_xp(xp: float) -> Array:
	var lv := 1
	var need := xp_for_level(1)
	var left := xp
	while left >= need and lv < int(D["pilot"]["max_level"]):
		left -= need
		lv += 1
		need = xp_for_level(lv)
	return [lv, left, need]


func pilot_level() -> int:
	return int(level_from_xp(float(S["pilot"]["xp"]))[0])


func perk_stats(ranks: Dictionary) -> Dictionary:
	var out := {}
	for pid in ranks:
		var p: Dictionary = perk_by_id.get(pid, {})
		if p.is_empty():
			continue
		var rk: Array = p["ranks"]
		for i in mini(int(ranks[pid]), rk.size()):
			_merge_stats(out, rk[i])
	return out


func _merge_stats(out: Dictionary, st: Dictionary) -> void:
	for k in st:
		if k == "supply" and out.has("supply"):
			out[k] = minf(out[k], st[k])
		else:
			out[k] = float(out.get(k, 0.0)) + float(st[k])


# ======================================================================
# ИССЛЕДОВАНИЯ, МОДУЛИ, ДЕТАЛИ (save.py / research_data.py / parts_data.py)
# ======================================================================
func plane_xp(pid: String) -> int:
	return int(S["plane_xp"].get(pid, 0))


func researched(pid: String, mid: String) -> bool:
	return mid.ends_with("0") or mid in S["research"].get(pid, [])


func bought(pid: String, mid: String) -> bool:
	return mid.ends_with("0") or mid in S["bought"].get(pid, [])


func installed(pid: String) -> Dictionary:
	var out := {}
	for s in D["slots"]:
		var best := 0
		var steps: int = (s["lv"].values()[0] as Array).size()
		for k in steps:
			if bought(pid, "%s%d" % [s["id"], k]):
				best = k
		out[s["id"]] = best
	return out


func track_levels(pid: String) -> Dictionary:
	var inst := installed(pid)
	var out := {}
	for t in D["tracks"]:
		out[t["id"]] = 0
	for s in D["slots"]:
		var step: int = inst[s["id"]]
		for tid in s["lv"]:
			out[tid] = int(s["lv"][tid][step])
	return out


func plane_researched(pid: String) -> bool:
	return pid in S["researched_planes"]


func part_level(pid: String) -> int:
	return int(S["parts"].get(pid, 0))


func equipment(pid: String) -> Dictionary:
	var eq: Dictionary = (S["equip"].get(pid, {}) as Dictionary).duplicate()
	var starter: Dictionary = D["parts"]["starter"]
	for cat in starter:
		if not eq.has(cat):
			eq[cat] = starter[cat]
	var out := {}
	for cat in eq:
		if eq[cat] and part_level(eq[cat]) > 0:
			out[cat] = eq[cat]
	return out


func part_stats(part: Dictionary, level: int) -> Dictionary:
	var out: Dictionary = (part["base"] as Dictionary).duplicate()
	for k in part["eff"]:
		out[k] = float(out.get(k, 0.0)) + float(part["eff"][k]) * level
	return out


func give_part(pid: String) -> String:
	var lv := part_level(pid)
	var part: Dictionary = part_by_id[pid]
	if lv == 0:
		S["parts"][pid] = 1
		return "new"
	if lv < int(D["parts"]["rarity"][part["rarity"]]["max"]):
		S["parts"][pid] = lv + 1
		return "up"
	return "max"


# ======================================================================
# ХАРАКТЕРИСТИКИ САМОЛЁТА (game/loadout.py)
# ======================================================================
func loadout(pid: String) -> Dictionary:
	var p: Dictionary = plane_by_id[pid]
	var T: Dictionary = D["loadout_tables"]
	var lv := track_levels(pid)
	var m := {}
	var heavy = null
	var heavy_pow := 1.0
	for cat in equipment(pid).values():
		var part: Dictionary = part_by_id[cat]
		_merge_stats(m, part_stats(part, part_level(cat)))
		if part["heavy"] != null:
			heavy = part["heavy"]
	_merge_stats(m, perk_stats(S["pilot"]["perks"]))
	if heavy != null:
		heavy_pow = 1.0 + _gm(m, "heavy_pow") / 100.0
	var L := {}
	L["id"] = pid
	L["lv"] = lv
	L["heavy"] = heavy
	L["heavy_pow"] = heavy_pow
	L["max_hp"] = float(p["hp"]) * (1.0 + float(T["ARM"][lv["armor"]])) * (1.0 + _gm(m, "hp_pct") / 100.0)
	L["speed"] = float(p["speed"]) * (1.0 + float(T["ENG"][lv["engine"]])) * (1.0 + _gm(m, "speed_pct") / 100.0)
	L["accel"] = float(L["speed"]) * 5.0 * float(p.get("agility", 1.0)) * (1.0 + _gm(m, "accel_pct") / 100.0)
	L["dmg"] = float(p["dmg"]) * (1.0 + float(T["DMG"][lv["dmg"]])) * (1.0 + _gm(m, "dmg_pct") / 100.0)
	L["rof"] = float(p["rof"]) * (1.0 + float(T["ROF"][lv["rof"]])) * (1.0 + _gm(m, "rof_pct") / 100.0)
	L["streams"] = 2 + int(lv["pattern"])
	L["gun"] = p["gun"]
	L["special"] = p["special"]
	L["special_lv"] = lv["special"]
	L["strikes"] = int(p["strikes"]) + int(T["STRIKES"][lv["strike"]]) + int(_gm(m, "strikes"))
	L["strike_dmg"] = float(T["STRIKE_DMG"][lv["strike"]]) * (1.0 + _gm(m, "strike_pct") / 100.0)
	L["crit"] = float(T["CRIT"][lv["aim"]]) + _gm(m, "crit") / 100.0
	L["crit_mult"] = 2.0
	L["bullet_speed"] = (1.0 + float(T["BSPD"][lv["aim"]])) * (1.0 + _gm(m, "bullet_speed_pct") / 100.0)
	L["hitbox"] = float(p["hitbox"]) * maxf(0.4, 1.0 + _gm(m, "hitbox_pct") / 100.0)
	L["dmg_taken"] = maxf(0.3, 1.0 + _gm(m, "taken_pct") / 100.0)
	L["repair_mult"] = 1.0 + _gm(m, "repair_pct") / 100.0
	L["air_mult"] = 1.0
	L["ground_mult"] = 1.0
	L["boss_mult"] = 1.0 + _gm(m, "boss_pct") / 100.0
	L["big_mult"] = 1.0 + _gm(m, "big_pct") / 100.0
	L["armor_mult"] = 1.0 + _gm(m, "armor_pct") / 100.0
	L["bomb_mult"] = 1.0
	L["pierce"] = false
	L["pierce_chance"] = _gm(m, "pierce") / 100.0
	L["burn"] = _gm(m, "burn_pct") / 100.0
	L["explosive"] = _gm(m, "explosive") / 100.0
	L["homing"] = _gm(m, "homing")
	L["first_delay"] = _gm(m, "first_delay")
	L["aim_noise"] = _gm(m, "aim_noise")
	L["efire_mult"] = maxf(0.5, 1.0 + _gm(m, "efire_pct") / 100.0)
	L["jam"] = _gm(m, "jam") / 100.0
	L["night_mult"] = 1.0 + _gm(m, "night_pct") / 100.0
	L["wep_cap"] = 2.5 * (1.0 + _gm(m, "wep_cap") / 100.0)
	L["wep_speed"] = 1.4 * (1.0 + _gm(m, "wep_speed") / 100.0)
	L["wep_regen"] = (1.0 / 7.0) * (1.0 + _gm(m, "wep_regen") / 100.0)
	L["wep_repair"] = _gm(m, "wep_repair") > 0.0
	L["extinguish"] = _gm(m, "extinguish") / 100.0
	L["roll_cd"] = 6.0 * maxf(0.35, 1.0 + _gm(m, "roll_cd") / 100.0)
	L["dodge"] = minf(0.4, _gm(m, "dodge") / 100.0)
	L["regen"] = _gm(m, "regen") / 100.0
	L["revive"] = _gm(m, "revive") / 100.0
	L["magnet"] = 26.0 + _gm(m, "magnet")
	L["combo_window"] = 1.6 + _gm(m, "combo_window")
	L["power_start"] = int(_gm(m, "power_start"))
	L["power_max"] = 2 + int(_gm(m, "power_max"))
	L["shield"] = int(_gm(m, "shield"))
	L["shield_cd"] = 55.0 + _gm(m, "shield_cd")
	L["wingmen"] = int(_gm(m, "wingman"))
	L["wing_mult"] = 1.0 + _gm(m, "wing_pct") / 100.0
	L["coin_mult"] = 1.0 + _gm(m, "coin_pct") / 100.0
	L["drop_mult"] = 1.0 + _gm(m, "drop_pct") / 100.0
	L["invuln"] = 1.2 + _gm(m, "invuln")
	L["enemy_bullet_mult"] = 1.0 + _gm(m, "ebullet_pct") / 100.0
	# особенности самолётов
	match pid:
		"hurricane":
			L["repair_mult"] += 0.25
		"p40":
			L["bomb_mult"] = 1.3
		"yak3":
			L["hitbox"] *= 0.7
		"spitfire":
			L["air_mult"] += 0.2
		"il2":
			L["dmg_taken"] *= 0.75
		"p47":
			L["ground_mult"] += 0.25
		"la7":
			L["pierce"] = true
		"p51":
			L["wingmen"] = maxi(L["wingmen"], 1)
		"mosquito":
			L["strikes"] += 1
			L["strike_dmg"] *= 1.5
		"tempest":
			L["crit"] += 0.10
			L["crit_mult"] = 3.0
		"meteor":
			L["bullet_speed"] *= 1.5
	return L


func _gm(m: Dictionary, k: String) -> float:
	return float(m.get(k, 0.0))


## Сложность и масштаб миссии (как World.__init__): множители для боя.
func world_mods(m: Dictionary, lo: Dictionary) -> Dictionary:
	var mi := float(m["level"]) * 7.0 / 26.0
	var diff: Dictionary = (D["difficulty"][difficulty()] as Dictionary).duplicate()
	diff["fire"] = float(diff["fire"]) * (1.0 + 0.07 * mi)
	diff["dmg"] = float(diff["dmg"]) * (1.0 + 0.10 * mi)
	diff["bullet"] = float(diff["bullet"]) * (1.0 + 0.03 * mi)
	return {"diff": diff, "hp_scale": 2.5 * pow(1.22, mi), "coin_scale": 1.0 + 0.25 * mi,
		"bullet_speed": float(diff["bullet"]) * float(lo["enemy_bullet_mult"]),
		"fire_mult": float(diff["fire"]) * float(lo["efire_mult"])}


# ======================================================================
# ИТОГИ ВЫЛЕТА (progress.py)
# ======================================================================
func _stat_value(key: String) -> int:
	match key:
		"stars":
			return total_stars()
		"parts":
			var n := 0
			for v in S["parts"].values():
				if int(v) > 0:
					n += 1
			return n
		"level":
			return pilot_level()
		"planes":
			return (S["planes"] as Array).size()
		"chapters":
			return chapters_done()
	return int(S["stats"].get(key, 0))


func _grant(reward: Array) -> String:
	var kind: String = reward[0]
	match kind:
		"coins":
			add_coins(float(reward[1]))
			return "%d монет" % int(reward[1])
		"skin":
			if not (reward[1] in S["skins"]):
				(S["skins"] as Array).append(reward[1])
			return "Окраска"
		"part":
			var res := give_part(reward[1])
			var part: Dictionary = part_by_id[reward[1]]
			if res == "max":
				add_coins(float(D["parts"]["rarity"][part["rarity"]]["sell"]))
			return "Деталь «%s»" % part["name"]
	return ""


func check_achievements() -> Array:
	var out := []
	for a in D["achievements"]:
		if a["id"] in S["ach"]:
			continue
		if _stat_value(a["stat"]) >= int(a["goal"]):
			(S["ach"] as Array).append(a["id"])
			out.append([a, _grant(a["reward"])])
	if not out.is_empty():
		out.append_array(check_achievements())
	return out


func open_crate(chapter: int) -> Dictionary:
	var rar_d: Dictionary = D["parts"]["rarity"]
	var w := {}
	for r in D["parts"]["rarity_order"]:
		w[r] = float(rar_d[r]["weight"])
	if chapter >= 3:
		w = {"C": 40.0, "R": 34.0, "E": 19.0, "L": 7.0}
	var total := 0.0
	for r in w:
		total += w[r]
	var x := rng.randf() * total
	var rar := "C"
	for r in w:
		x -= w[r]
		if x <= 0.0:
			rar = r
			break
	var pool := []
	for p in D["parts"]["parts"]:
		if p["rarity"] == rar and (float(p["price"]) > 0.0 or rar == "L"):
			pool.append(p)
	var part: Dictionary = pool[rng.randi() % pool.size()]
	var res := give_part(part["id"])
	var c := 0
	if res == "max":
		c = int(rar_d[rar]["sell"])
		add_coins(c)
	S["stats"]["crates"] = int(S["stats"].get("crates", 0)) + 1
	return {"part": part["id"], "result": res, "coins": c}


## Что можно изучить за опыт самолёта (progress.research_ready) — для уведомлений в итогах.
func research_ready(pid: String) -> Array:
	var out := []
	if not owns(pid):
		return out
	var xp := plane_xp(pid)
	for ch in plane_by_id[pid]["children"]:
		var cid: String = ch[0]
		if not plane_researched(cid) and researched(pid, ch[1]) and xp >= int(plane_by_id[cid]["tree"]["xp"]):
			out.append(["МОЖНО ИЗУЧИТЬ", plane_by_id[cid]["short"]])
	for mod in plane_by_id[pid]["modules"]:
		if int(mod["step"]) == 0 or researched(pid, mod["id"]):
			continue
		var reqs_ok := true
		for r in mod["reqs"]:
			if not researched(pid, r):
				reqs_ok = false
		if reqs_ok and xp >= int(mod["xp"]):
			out.append(["МОЖНО ИЗУЧИТЬ", mod["name"]])
	return out


func apply_result(res: Dictionary) -> Dictionary:
	var m: Dictionary = mission_by_id[res["mission"]]
	var before_level := pilot_level()
	var summary := {"xp": 0, "levels": 0, "crates": [], "achievements": [], "unlocks": [], "first": false,
		"chapter_done": false}
	add_coins(float(res["coins"]) + float(res["reward"]))
	var st: Dictionary = S["stats"]
	for k in res.get("stats", {}):
		if k == "best_combo":
			st[k] = maxi(int(st.get(k, 0)), int(res["stats"][k]))
		else:
			st[k] = int(st.get(k, 0)) + int(res["stats"][k])
	var crates := int(res.get("crates", 0))
	if res["victory"]:
		var prev := stars(m["id"])
		var rec: Dictionary = S["missions"].get(m["id"], {"stars": 0, "score": 0})
		var first := int(rec["stars"]) == 0 and int(res["stars"]) > 0
		rec["stars"] = maxi(int(rec["stars"]), int(res["stars"]))
		rec["score"] = maxi(int(rec["score"]), int(res["score"]))
		S["missions"][m["id"]] = rec
		summary["first"] = first
		if first and m["id"] == chapter_final(int(m["chapter"])):
			summary["chapter_done"] = true
			crates += 1
		if int(res["stars"]) == 3 and prev < 3:
			crates += 1
	var xp: int = int(res["score"]) / 40 + int(res["kills"]) * 3 + ((150 + 40 * int(m["level"])) if res["victory"] else 40)
	S["pilot"]["xp"] = int(S["pilot"]["xp"]) + xp
	summary["xp"] = xp
	summary["levels"] = pilot_level() - before_level
	var pid: String = res.get("plane", selected())
	var before_ready := research_ready(pid)
	var pxp := int(xp * float(D["research"]["plane_xp_mult"]))
	S["plane_xp"][pid] = plane_xp(pid) + pxp
	var free := int(pxp * float(D["research"]["free_share"]))
	S["free_xp"] = int(S["free_xp"]) + free
	summary["plane"] = pid
	summary["plane_xp"] = pxp
	summary["free_xp"] = free
	var fresh := []
	for it in research_ready(pid):
		if not (it in before_ready):
			fresh.append(it)
	(summary["unlocks"] as Array).append_array(fresh.slice(0, 2))
	for i in crates:
		(summary["crates"] as Array).append(open_crate(int(m["chapter"])))
	summary["achievements"] = check_achievements()
	write()
	return summary
