extends "res://scripts/mission_view.gd"
## Этап 2: бой миссии в 3D. Логика — перенос aces/game (world.py, player.py,
## entities.py, fire.py, missions.py) на поле 288×360 в координатах игры;
## 3D-позиции получаются проекцией поля на плоскость полёта (BattleField).
## Данные (снаряжение, враги, волны, цели, сложность) посчитаны кодом игры
## и лежат в level.json → battle (tools/voxel/terrain3d.battle_data).
##
## Управление: стрелки/WASD — полёт, огонь автоматический, Shift — форсаж,
## C/V — «бочка», X — авиаудар, Esc — пауза, R — заново, F1–F7 — качество, F8 — отладка.

const FW := 288.0
const FH := 360.0
const FLY := ALT + 6.0             # высота плоскости полёта
const UP := -PI / 2.0
const SCROLL := 26.0
## Самолёты и бонусы на экране в 1,15 раза крупнее спрайтов 2D-игры: на любой высоте поля
## одинаково (иначе из-за перспективы самолёт игрока внизу занимал треть ширины поля).
const SPRITE_K := 1.15
const EB_R := {"e_small": 2.2, "e_mid": 3.0, "e_big": 4.0, "e_shell": 2.2, "e_needle": 1.6}
const GOAL_NAMES := {"radar": "РАДАРЫ", "tiger": "ТИГРЫ", "loco": "ПАРОВОЗЫ", "fuel": "СКЛАДЫ ГСМ", "me262": "ME 262"}
const TOD_NAMES := {"day": "ДЕНЬ", "dawn": "РАССВЕТ", "sunset": "ЗАКАТ", "night": "НОЧЬ"}


class Air:
	var eid := ""
	var d: Dictionary
	var x := 0.0
	var y := 0.0
	var x0 := 0.0
	var y0 := 0.0
	var move := ""
	var t := 0.0
	var hp := 1.0
	var max_hp := 1.0
	var r := 10.0
	var speed := 90.0
	var dir := 1
	var stop_y := 80.0
	var phase := 0.0
	var amp := 12.0
	var hold := 3.5
	var vx0 := 0.0
	var cd := 1.0
	var vx := 0.0
	var vy := 0.0
	var bank := 0.0
	var dead := false
	var escaped := false
	var group := 0
	var flash := 0.0
	var smoke_t := 0.0
	var heavy := false
	var node: Node3D
	var is_air := true


class Gnd:
	var kind := ""
	var d: Dictionary
	var x := 0.0            # мир: от центра поля
	var wy := 0.0
	var z := 6.0
	var yaw := 0.0
	var speed := 0.0
	var follow := ""
	var hp := 1.0
	var max_hp := 1.0
	var r := 10.0
	var cd := 1.0
	var t := 0.0
	var dead := false
	var escaped := false
	var wreck := false
	var smoke := 0.0
	var flash := 0.0
	var hunt := false
	var armored := false
	var heavy := false
	var fx := 0.0           # проекция на поле
	var fy := -999.0
	var node: Node3D
	var extra: Node3D
	var is_air := false


class Shot:
	var x := 0.0
	var y := 0.0
	var vx := 0.0
	var vy := 0.0
	var dmg := 0.0
	var r := 3.0
	var kind := "mg"
	var pierce := 0
	var crit := false
	var accel := 0.0
	var dead := false
	var hit: Object = null


class Pick:
	var kind := ""
	var x := 0.0
	var y := 0.0
	var vx := 0.0
	var vy := 0.0
	var t := 0.0
	var value := 0
	var dead := false


var B: Dictionary
var lo: Dictionary
var diff: Dictionary
var field: BattleField
var fx: BattleFx
var hud: BattleHud
var rng := RandomNumberGenerator.new()
var _scenes := {}
var _air_d := {}
var _gnd_d := {}
var _road: Array = []
var _rail: Array = []

var t := 0.0
var state := "intro"
var state_t := 0.0
var scroll_v := 0.0
var paused := false
var debug_hud := false
var score := 0
var coins := 0.0
var kills := 0
var air_kills := 0
var ground_kills := 0
var spawned := 0
var combo := 0
var combo_t := 0.0
var max_combo := 0
var crates := 0
var groups := {}
var enemies: Array = []
var ground: Array = []
var pbullets: Array = []
var ebullets: Array = []
var pickups: Array = []
var timers: Array = []
var popups: Array = []
var spawn_i := 0
var g_i := 0
var result := {}
var banner := ["", ""]
var banner_t := 0.0
var hunt_kind := ""
var hunt_need := 0
var hunt_n := 0
var hunt_killed := 0

# игрок (Player из aces/game/player.py)
var px := FW / 2.0
var py := FH + 40.0
var pvx := 0.0
var pvy := 0.0
var hp := 100.0
var alive := true
var power := 0
var fire_cd := 0.0
var special_cd := 1.0
var alt_shot := 0
var strikes := 2
var invuln := 2.0
var bank := 0.0
var wep := 2.5
var wep_on := false
var roll_t := 0.0
var roll_cd := 0.0
var roll_dir := 1
var intro := true
var dmg_total := 0.0
var p_t := 0.0

var _parts: Array = []         # падающие части сбитых самолётов: [узел, скорость, угл. скорость, дым, корпус?, время]
var _craters: Array = []       # [узел, wy]
var _hmap: Dictionary

# сложность и масштаб миссии (World.__init__): считаются из сохранения
var hp_scale := 1.0
var coin_scale := 1.0
var e_bullet_speed := 1.0
var fire_mult := 1.0
var heavy_cd := 1.5
var _end_t := -1.0

var _pb_mm: MultiMesh
var _eb_mm: MultiMesh
var _coin_mm: MultiMesh
var _box_mm: MultiMesh


func _ready() -> void:
	static_ground = false
	if Game.ok:
		mission_id = Game.mission
	super()
	if level.is_empty():
		return
	B = level["battle"]
	# самолёт, улучшения, детали и навыки — из сохранения (Game.loadout = aces/game/loadout.py)
	if Game.ok and Game.owns(Game.selected()):
		lo = Game.loadout(Game.selected())
	else:
		lo = B["loadout"]
	var mods: Dictionary = Game.world_mods(Game.mission_by_id[mission_id], lo) if Game.ok \
		else {"diff": B["diff"], "hp_scale": B["hp_scale"], "coin_scale": B["coin_scale"],
			"bullet_speed": B["bullet_speed"], "fire_mult": B["fire_mult"]}
	diff = mods["diff"]
	hp_scale = mods["hp_scale"]
	coin_scale = mods["coin_scale"]
	e_bullet_speed = mods["bullet_speed"]
	fire_mult = mods["fire_mult"]
	rng.seed = 1944
	for a in B["air"]:
		_air_d[a["id"]] = a
	for g in B["ground"]:
		_gnd_d[g["id"]] = g
	_road = B["road_x"] if B["road_x"] != null else []
	_rail = B["rail_x"] if B["rail_x"] != null else []
	groups = B["groups"].duplicate()
	_hmap = level.get("hmap", {})
	var goal: Dictionary = B["goal"]
	hunt_kind = goal.get("kind", "")
	hunt_need = int(goal.get("need", 0))
	hunt_n = int(goal.get("spawn", hunt_need + 2))
	# самолёт игрока — в мировых координатах, а не на «стойке» камеры
	if _player:
		_player.queue_free()
	_spin.clear()
	player_plane = lo["id"] if lo.has("id") else B["plane"]
	_player = _spawn_plane(player_plane, self)
	hp = lo["max_hp"]
	power = min(int(lo["power_start"]), int(lo["power_max"]))
	strikes = int(lo["strikes"])
	wep = lo["wep_cap"]
	field = BattleField.new(_cam, fov)
	fx = BattleFx.new()
	add_child(fx)
	_make_bullet_meshes()
	hud = BattleHud.new()
	var ui := CanvasLayer.new()
	add_child(ui)
	ui.add_child(hud)
	_hud.visible = false
	_setup_input()
	banner = ["ОХОТА: " + str(level["name"]).to_upper() if B["type"] == "hunt" else str(level["name"]).to_upper(),
		"Уничтожить: %s %d" % [GOAL_NAMES.get(hunt_kind, "ЦЕЛИ"), hunt_need] if hunt_kind != "" else ""]
	banner_t = 3.2


func _setup_input() -> void:
	var keys := {"mv_left": [KEY_LEFT, KEY_A], "mv_right": [KEY_RIGHT, KEY_D], "mv_up": [KEY_UP, KEY_W],
		"mv_down": [KEY_DOWN, KEY_S], "boost": [KEY_SHIFT], "roll": [KEY_C, KEY_V], "strike": [KEY_X],
		"pause": [KEY_ESCAPE, KEY_P], "restart": [KEY_R], "debug": [KEY_F8]}
	for action in keys:
		if not InputMap.has_action(action):
			InputMap.add_action(action)
			for k in keys[action]:
				var ev := InputEventKey.new()
				ev.physical_keycode = k
				InputMap.action_add_event(action, ev)


func _glow_mat(c: Color, e: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = c
	m.emission_enabled = true
	m.emission = c
	m.emission_energy_multiplier = e
	return m


func _mm_node(mesh: Mesh, mat: Material, colors := false, count := 600) -> MultiMesh:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = colors
	mm.mesh = mesh
	mm.instance_count = count
	mm.visible_instance_count = 0
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)
	return mm


func _make_bullet_meshes() -> void:
	var cap := CapsuleMesh.new()
	cap.radius = 0.6
	cap.height = 6.0
	_pb_mm = _mm_node(cap, _glow_mat(Color(1.0, 0.88, 0.45), 3.0))
	var orb := SphereMesh.new()
	orb.radius = 1.0
	orb.height = 2.0
	orb.radial_segments = 8
	orb.rings = 4
	_eb_mm = _mm_node(orb, _glow_mat(Color(1.0, 0.5, 0.18), 3.0), false, 800)
	var coin := CylinderMesh.new()
	coin.top_radius = 3.0
	coin.bottom_radius = 3.0
	coin.height = 0.8
	coin.radial_segments = 12
	var cm := StandardMaterial3D.new()
	cm.vertex_color_use_as_albedo = true
	cm.metallic = 0.5
	cm.roughness = 0.35
	_coin_mm = _mm_node(coin, cm, true, 200)
	var box := BoxMesh.new()
	box.size = Vector3(6, 6, 6)
	var bm := StandardMaterial3D.new()
	bm.vertex_color_use_as_albedo = true
	bm.emission_enabled = true
	bm.emission = Color(0.25, 0.2, 0.1)
	_box_mm = _mm_node(box, bm, true, 40)


func _scene(model: String) -> PackedScene:
	if not _scenes.has(model):
		var p := ASSETS + "props/%s.glb" % model
		_scenes[model] = load(p) if ResourceLoader.exists(p) else null
	return _scenes[model]


# ======================================================================
# ГЛАВНЫЙ ЦИКЛ (World.update)
# ======================================================================
func _process(delta: float) -> void:
	if level.is_empty():
		return
	if Input.is_action_just_pressed("pause") and result.is_empty():
		paused = not paused
	if Input.is_action_just_pressed("restart") and (paused or not result.is_empty()):
		get_tree().reload_current_scene()
		return
	if Input.is_action_just_pressed("debug"):
		debug_hud = not debug_hud
		_hud.visible = debug_hud
	var dt: float = 0.0 if paused else min(delta, 0.05)
	if dt > 0.0:
		_step(dt)
	if _end_t > 0.0:
		_end_t -= delta
		if _end_t <= 0.0:
			get_tree().change_scene_to_file("res://scenes/debrief.tscn")
			return
	if paused and Input.is_key_pressed(KEY_Q):
		get_tree().change_scene_to_file("res://scenes/campaign.tscn")
		return
	_rig.position = Vector3(0.0, 0.0, -scroll)
	field.begin_frame()
	_spin_props(delta if not paused else 0.0)
	_stream()
	_update_clouds(dt)
	_sync_visuals(delta)
	if debug_hud:
		_update_debug_hud()
	_update_hud()


func _step(dt: float) -> void:
	t += dt
	state_t += dt
	scroll_v += (SCROLL - scroll_v) * min(1.0, dt * 0.8)
	var max_scroll := float(level["length"]) - AHEAD - 20.0
	if scroll + scroll_v * dt > max_scroll:
		scroll_v = 0.0
	scroll += scroll_v * dt
	_rig.position = Vector3(0.0, 0.0, -scroll)
	field.begin_frame()
	if banner_t > 0.0:
		banner_t -= dt
	for tm in timers.duplicate():
		tm[0] -= dt
		if tm[0] <= 0.0:
			timers.erase(tm)
			var fn: Callable = tm[1]
			fn.call()
	match state:
		"intro":
			if state_t > 1.5:
				_set_state("play")
		"play":
			var lt := t - 1.5
			var sp: Array = B["air_spawns"]
			while spawn_i < sp.size() and float(sp[spawn_i]["t"]) <= lt:
				_spawn_air(sp[spawn_i])
				spawn_i += 1
			if lt >= float(B["duration"]):
				_set_state("wrap")
		"wrap":
			if (enemies.is_empty() and state_t > 2.0) or state_t > 7.0:
				_end_mission()
		"clear":
			if state_t > 4.0 and result.is_empty():
				_finish(true)
		"dead":
			if state_t > 2.8 and result.is_empty():
				_finish(false)
	_spawn_ground()
	_update_player(dt)
	for e in enemies:
		_update_air(e, dt)
	for g in ground:
		_update_ground(g, dt)
	for b in pbullets:
		b.x += b.vx * dt
		b.y += b.vy * dt
		if b.y < -12 or b.y > FH + 12 or b.x < -12 or b.x > FW + 12:
			b.dead = true
	for b in ebullets:
		if b.accel != 0.0:
			var k: float = 1.0 + b.accel * dt
			b.vx *= k
			b.vy *= k
		b.x += b.vx * dt
		b.y += b.vy * dt
		if b.y < -20 or b.y > FH + 20 or b.x < -20 or b.x > FW + 20:
			b.dead = true
	for p in pickups:
		_update_pickup(p, dt)
	for pp in popups:
		pp[4] += dt
	_update_parts(dt)
	_update_craters()
	if combo_t > 0.0:
		combo_t -= dt
		if combo_t <= 0.0:
			combo = 0
	_collide()
	enemies = enemies.filter(func(e): return not e.dead)
	ground = ground.filter(func(g): return not g.dead)
	pbullets = pbullets.filter(func(b): return not b.dead)
	ebullets = ebullets.filter(func(b): return not b.dead)
	pickups = pickups.filter(func(p): return not p.dead)
	popups = popups.filter(func(pp): return pp[4] < 1.3)


func _set_state(s: String) -> void:
	state = s
	state_t = 0.0


func _later(delay: float, fn: Callable) -> void:
	timers.append([delay, fn])


func _popup(text: String, x: float, y: float, col := Color(1.0, 0.9, 0.47), big := false) -> void:
	popups.append([text, field.to_screen(x, y), x, col, 0.0, big])


# ======================================================================
# ИГРОК
# ======================================================================
func _update_player(dt: float) -> void:
	p_t += dt
	if not alive:
		return
	if intro:
		py -= 120.0 * dt
		if py <= FH - 70.0:
			intro = false
		return
	var mv := Input.get_vector("mv_left", "mv_right", "mv_up", "mv_down")
	var dx := mv.x
	var dy := mv.y
	var spd: float = lo["speed"]
	wep_on = false
	if Input.is_action_pressed("boost") and wep > 0.02 and (dx != 0.0 or dy != 0.0):
		spd *= float(lo["wep_speed"])
		wep = max(0.0, wep - dt)
		wep_on = true
		if rng.randf() < 0.5:
			fx.smoke(field.to_world(px, py + 12.0, FLY), false)
	else:
		wep = min(float(lo["wep_cap"]), wep + float(lo["wep_cap"]) * float(lo["wep_regen"]) * dt)
	roll_cd = max(0.0, roll_cd - dt)
	if Input.is_action_just_pressed("roll") and roll_cd <= 0.0 and roll_t <= 0.0:
		roll_t = 0.45
		roll_cd = lo["roll_cd"]
		roll_dir = (1 if dx > 0 else -1) if abs(dx) > 0.1 else (1 if bank >= 0 else -1)
	if roll_t > 0.0:
		roll_t -= dt
		dx = roll_dir * 1.0
		spd *= 1.7
	var acc: float = float(lo["accel"]) * (3.0 if roll_t > 0.0 else 1.0)
	pvx = move_toward(pvx, dx * spd, acc * dt)
	pvy = move_toward(pvy, dy * spd, acc * dt)
	px = clamp(px + pvx * dt, 10.0, FW - 10.0)
	py = clamp(py + pvy * dt, 16.0, FH - 14.0)
	var target_bank := -1.0 if pvx < -20.0 else (1.0 if pvx > 20.0 else 0.0)
	bank += (target_bank - bank) * min(1.0, dt * 10.0)
	fire_cd -= dt
	if fire_cd <= 0.0 and roll_t <= 0.0:
		fire_cd = 1.0 / float(lo["rof"])
		_shoot()
	special_cd -= dt
	if special_cd <= 0.0:
		_fire_special()
	if lo.get("heavy") != null:
		heavy_cd -= dt
		if heavy_cd <= 0.0:
			_fire_heavy()
	if Input.is_action_just_pressed("strike"):
		_air_strike()
	if invuln > 0.0:
		invuln -= dt
	if hp < float(lo["max_hp"]) * 0.35 and rng.randf() < 0.3:
		fx.smoke(field.to_world(px, py + 4.0, FLY))


func _bullet(x: float, y: float, ang: float, kind: String, dmg: float, spd := 420.0) -> Shot:
	var b := Shot.new()
	b.x = x
	b.y = y
	var s := spd * float(lo["bullet_speed"])
	b.vx = cos(ang) * s
	b.vy = sin(ang) * s
	b.dmg = dmg
	b.kind = kind
	b.r = 3.0 if kind in ["mg", "mg2"] else 4.0
	if rng.randf() < float(lo["crit"]):
		b.crit = true
		b.dmg *= float(lo["crit_mult"])
	if (bool(lo.get("pierce", false)) and kind == "cannon") or rng.randf() < float(lo.get("pierce_chance", 0.0)):
		b.pierce = max(b.pierce, 1)
	pbullets.append(b)
	return b


func _shoot() -> void:
	var n: int = min(9, int(lo["streams"]) + power)
	var dmg: float = float(lo["dmg"]) * (1.0 + 0.12 * power)
	var x := px
	var y := py - 10.0
	var g: String = lo["gun"]
	alt_shot ^= 1
	fx.flash(field.to_world(x, y, FLY), 0.6)
	if g == "mg" or g == "mixed":
		var mg_n: int = n if g == "mg" else maxi(1, n - 1)
		if g == "mixed" and alt_shot:
			_bullet(x, y - 2, UP, "cannon", dmg * 2.0, 380)
		var spread: float = max(0, mg_n - 3) * 0.045
		for i in mg_n:
			var k: float = i - (mg_n - 1) / 2.0
			var off: float = k * (5.0 if g == "mg" else 4.0)
			if g == "mixed" and abs(off) < 3:
				off = 3.0 * (1.0 if k >= 0 else -1.0)
			var a: float = UP + (k / maxf(1.0, (mg_n - 1) / 2.0)) * spread if mg_n > 1 else UP
			if i % 2 == alt_shot or mg_n <= 2:
				_bullet(x + off, y + abs(k) * 2.0, a, "mg", dmg * (0.85 if g == "mixed" else 1.0))
	elif g == "cannon" or g == "jet":
		var cn: int = 1 + n / 2
		var spread: float = max(0, cn - 2) * 0.05
		for i in cn:
			var k: float = i - (cn - 1) / 2.0
			var a: float = UP + (k / maxf(1.0, (cn - 1) / 2.0)) * spread if cn > 1 else UP
			if i % 2 == alt_shot or cn == 1:
				_bullet(x + k * 6.0, y + abs(k) * 2.0, a, "cannon", dmg * 2.0, 400 if g == "cannon" else 470)
	else:   # focus
		for i in n:
			var k: float = i - (n - 1) / 2.0
			if i % 2 == alt_shot or n <= 2:
				_bullet(x + k * 2.2, y - 2.0, UP + k * 0.006, "mg", dmg * 1.3)
	if int(lo["lv"]["pattern"]) >= 5 and alt_shot:
		for sgn in [-1.0, 1.0]:
			_bullet(x + sgn * 8.0, y + 6.0, UP + sgn * 0.55, "mg", dmg * 0.8)


func _fire_special() -> void:
	var lv := int(lo["special_lv"])
	var pw := 1.0 + 0.25 * int(lv >= 1) + 0.25 * int(lv >= 4)
	var count := 1 + int(lv >= 2) + int(lv >= 4) + int(lv >= 5)
	var rate := 1.5 if lv >= 3 else 1.0
	var sp: String = lo["special"]
	if sp == "cannon":
		special_cd = 1.1 / rate
		for i in count:
			var k: float = i - (count - 1) / 2.0
			var b := _bullet(px + k * 6.0, py - 14.0, UP + k * 0.08, "cannon", float(lo["dmg"]) * 4.0 * pw, 360)
			b.pierce = 2
	elif sp == "rockets":
		special_cd = 1.7 / rate
		for i in count + 1:
			var side := -1.0 if i % 2 == 0 else 1.0
			_bullet(px + side * 8.0, py - 4.0, UP + side * 0.05, "cannon", float(lo["dmg"]) * 3.6 * pw, 300)
	else:   # бомбы — по наземным целям под самолётом
		special_cd = 1.5 / rate
		var bx := px
		var by := py - 4.0
		var dmg := float(lo["dmg"]) * 7.0 * pw * float(lo.get("bomb_mult", 1.0))
		_later(0.55, _ground_blast.bind(bx, by - 22.0 + scroll_v * 0.27, 22.0 + lv * 2.0, dmg))


## Тяжёлое вооружение из оснащения (Player.fire_heavy): ракеты, бомбы, пушка 37 мм,
## кассеты, напалм, хвостовой стрелок. Ракеты летят прямо (без подводки).
func _fire_heavy() -> void:
	var pw: float = lo["heavy_pow"]
	var dm: float = lo["dmg"]
	match str(lo["heavy"]):
		"rockets", "hvar":
			var hv: bool = lo["heavy"] == "hvar"
			heavy_cd = 2.4 if hv else 2.6
			for side in [-1.0, 1.0]:
				_bullet(px + side * 8.0, py - 4.0, UP + side * 0.04, "cannon", dm * (7.0 if hv else 3.5) * pw, 330)
		"tailgun":
			heavy_cd = 0.32 / pw
			var best = null
			var bd := 160.0 * 160.0
			for e in enemies:
				if e.dead or e.y < py - 30:
					continue
				var d: float = (e.x - px) * (e.x - px) + (e.y - py) * (e.y - py)
				if d < bd:
					bd = d
					best = e
			if best != null:
				_bullet(px, py + 8.0, atan2(best.y - py, best.x - px) + rng.randf_range(-0.05, 0.05), "mg", dm * 0.7 * pw, 360)
		"bombs":
			heavy_cd = 2.2
			_later(0.55, _ground_blast.bind(px, py - 26.0, 24.0, dm * 7.0 * pw * float(lo["bomb_mult"])))
		"cannon37":
			heavy_cd = 1.6
			var b := _bullet(px, py - 16.0, UP, "cannon", dm * 6.0 * pw, 340)
			b.pierce = 3
		"cluster":
			heavy_cd = 3.0
			for i in 8:
				var a: float = i / 8.0 * TAU
				_later(0.45 + i * 0.03, _ground_blast.bind(px + cos(a) * 14.0, py - 30.0 + sin(a) * 10.0, 12.0,
					dm * 3.0 * pw * float(lo["bomb_mult"])))
		"napalm":
			heavy_cd = 3.5
			_later(0.55, _ground_blast.bind(px, py - 26.0, 30.0, dm * 4.0 * pw * 3.0))


func _hit_player(dmg: float) -> bool:
	if invuln > 0.0 or not alive or intro or roll_t > 0.0:
		return false
	dmg *= float(lo["dmg_taken"])
	hp -= dmg
	dmg_total += dmg
	invuln = lo["invuln"]
	if power > 0:
		power -= 1
	if hp <= 0.0:
		hp = 0.0
		alive = false
		fx.explode(field.to_world(px, py, FLY), "big")
		if _player:
			_break_apart(_player, player_plane, _air_velocity(px, py, pvx, pvy))
			_player.visible = false
		_set_state("dead")
		banner = ["САМОЛЁТ СБИТ", "Миссия провалена"]
		banner_t = 4.0
	return true


func _air_strike() -> void:
	if strikes <= 0 or not alive or state in ["clear", "dead"]:
		return
	strikes -= 1
	invuln = max(invuln, 1.2)
	ebullets.clear()
	var dmg := float(lo["dmg"]) * 12.0 * float(lo["strike_dmg"]) + 40.0
	for i in 10:
		_later(0.25 + i * 0.07, _strike_boom.bind(i))
	_later(0.5, _strike_hit.bind(dmg))


func _strike_boom(i: int) -> void:
	_ground_hit(_ground_point(rng.randf_range(20, FW - 20), rng.randf_range(30, FH - 40)), i % 2 == 0)


func _strike_hit(dmg: float) -> void:
	for e in enemies + ground:
		if not e.dead and _fy(e) > -10.0 and _fy(e) < FH:
			_damage(e, dmg)


# ======================================================================
# ВРАГИ В ВОЗДУХЕ (AirEnemy)
# ======================================================================
func _spawn_air(s: Dictionary) -> void:
	var e := Air.new()
	e.eid = s["eid"]
	e.d = _air_d[e.eid]
	e.x = s["x"]
	e.y = s["y"]
	e.x0 = e.x
	e.y0 = e.y
	e.move = s["move"]
	e.hp = float(e.d["hp"]) * float(diff["hp"]) * hp_scale
	e.max_hp = e.hp
	e.r = e.d["r"]
	e.speed = float(e.d["speed"]) * float(s["spd"])
	e.dir = int(s["dir"])
	e.stop_y = s["stop_y"]
	e.phase = s["phase"]
	e.amp = s["amp"]
	e.hold = s["hold"]
	e.vx0 = s["vx0"]
	e.cd = s["cd"]
	e.group = int(s["group"])
	e.heavy = bool(e.d.get("heavy", false))
	e.node = _spawn_plane(e.eid, self)
	enemies.append(e)
	spawned += 1


func _update_air(e: Air, dt: float) -> void:
	e.t += dt
	var tt := e.t
	var ox := e.x
	var oy := e.y
	var sp := e.speed
	match e.move:
		"dive":
			e.y += sp * dt
			e.x = e.x0 + sin(tt * 1.6 + e.phase) * e.amp
		"swoop":
			e.y += sp * dt * 0.9
			var k: float = min(1.0, tt * 0.55)
			e.x = e.x0 + e.dir * (1.0 - cos(k * PI)) * e.amp
		"side":
			e.x += e.dir * sp * dt
			e.y = e.y0 + sin(tt * 1.4 + e.phase) * 14.0 + tt * 12.0
		"strafe":
			if e.y < e.stop_y and tt < 4.0:
				e.y += sp * dt
			elif tt < e.hold:
				e.x += sin(tt * 1.3 + e.phase) * 22.0 * dt
				e.y += 6.0 * dt
			else:
				e.y += sp * 1.4 * dt
		"bomber":
			e.y += sp * dt
			e.x += sin(tt * 0.5 + e.phase) * 6.0 * dt
		"pass":
			e.x += e.vx0 * dt
			e.y += sp * dt
		"climb":
			if tt < 1.2:
				e.y = FH + 30.0
			else:
				e.y -= sp * dt
		"loop":
			if tt < 1.2:
				e.y += sp * dt
			elif tt < 1.2 + TAU / 2.2:
				var a := (tt - 1.2) * 2.2
				e.x += cos(a) * sp * dt * e.dir
				e.y += sin(a) * sp * dt * 0.6 + 10.0 * dt
			else:
				e.y += sp * 1.2 * dt
	e.vx = (e.x - ox) / max(dt, 0.0001)
	e.vy = (e.y - oy) / max(dt, 0.0001)
	e.bank = -1.0 if e.vx < -25.0 else (1.0 if e.vx > 25.0 else 0.0)
	e.cd -= dt
	if e.cd <= 0.0:
		var cd: Array = e.d["cd"]
		e.cd = rng.randf_range(cd[0], cd[1]) / fire_mult
		if e.y > 8 and e.y < FH * 0.72 and e.x > 4 and e.x < FW - 4 and e.d["fire"] != null:
			_fire(e.x, e.y + e.r * 0.6, e.d["fire"])
	if e.flash > 0.0:
		e.flash -= dt
	if e.hp < e.max_hp * 0.5:
		e.smoke_t -= dt
		if e.smoke_t <= 0.0:
			e.smoke_t = 0.07
			fx.smoke(field.to_world(e.x, e.y - e.r * 0.3, FLY + 4.0))
	var gone := e.y < -40.0 and tt > 1.5 if e.move == "climb" else \
		(e.y > FH + 50 or e.x < -70 or e.x > FW + 70 or e.y < -200)
	if gone:
		e.dead = true
		e.escaped = true
		if e.node:
			e.node.queue_free()


# ======================================================================
# НАЗЕМНЫЕ ЦЕЛИ (GroundUnit)
# ======================================================================
func _spawn_ground() -> void:
	var gs: Array = level["ground"]
	while g_i < gs.size() and float(gs[g_i]["wy"]) <= scroll + AHEAD - 40.0:
		var s: Dictionary = gs[g_i]
		g_i += 1
		if not (state in ["intro", "play", "wrap"]) or float(s["wy"]) < scroll - 60.0:
			continue
		var g := Gnd.new()
		g.kind = s["kind"]
		g.d = _gnd_d.get(g.kind, {"hp": 30, "score": 100, "coins": 20, "fire": null, "cd": [9, 9], "r": 10})
		g.x = s["x"]
		g.wy = s["wy"]
		g.z = s["z"]
		g.yaw = s["yaw"]
		g.speed = s["speed"]
		g.follow = s["follow"] if s["follow"] != null else ""
		g.hp = float(g.d["hp"]) * float(diff["hp"]) * hp_scale
		g.max_hp = g.hp
		g.r = g.d["r"]
		var cd: Array = g.d["cd"]
		g.cd = rng.randf_range(cd[0], cd[1]) / float(diff["fire"])
		g.t = rng.randf() * 3.0
		g.armored = bool(g.d.get("armored", false))
		g.heavy = g.kind in ["destroyer", "cargo", "factory", "tiger"]
		g.hunt = bool(s["hunt"]) or g.kind == hunt_kind
		if s["model"] != null and _scene(s["model"]):
			g.node = _scene(s["model"]).instantiate()
			add_child(g.node)
			VoxelEnv.prepare(g.node)
			g.node.scale = Vector3.ONE * float(s["scale"])
		if s["extra"] != null and _scene(s["extra"]):
			g.extra = _scene(s["extra"]).instantiate()
			add_child(g.extra)
			VoxelEnv.prepare(g.extra)
			g.extra.position = Vector3(g.x, g.z, -g.wy)
		_place_ground(g)
		ground.append(g)
		spawned += 1


func _curve_x(c: Array, wy: float) -> float:
	var i := int(clamp(wy / float(B["curve_step"]), 0, c.size() - 1))
	return c[i]


func _place_ground(g: Gnd) -> void:
	if g.node:
		g.node.position = Vector3(g.x, g.z + (0.5 if g.extra else 0.0), -g.wy)
		g.node.rotation = Vector3(0, deg_to_rad(g.yaw), 0)


func _fy(o) -> float:
	return o.fy if not o.is_air else o.y


func _update_ground(g: Gnd, dt: float) -> void:
	g.t += dt
	if g.speed != 0.0 and not g.wreck:
		g.wy += g.speed * dt
		var c := _road if g.follow == "road" else (_rail if g.follow == "rail" else [])
		if c.size() > 2:
			var x0 := _curve_x(c, g.wy - 2.0)
			var x1 := _curve_x(c, g.wy + 2.0)
			g.x = (x0 + x1) / 2.0
			g.yaw = -rad_to_deg(atan2(x1 - x0, 4.0)) + (180.0 if g.speed < 0 else 0.0)
		_place_ground(g)
	var f := field.to_field(Vector3(g.x, g.z + 4.0, -g.wy))
	g.fx = f.x
	g.fy = f.y
	if g.wreck:
		g.smoke -= dt
		if g.smoke > 0.0 and rng.randf() < 0.25:
			fx.smoke(Vector3(g.x, g.z + 4.0, -g.wy))
	else:
		g.cd -= dt
		if g.cd <= 0.0:
			var cd: Array = g.d["cd"]
			g.cd = rng.randf_range(cd[0], cd[1]) / fire_mult
			if g.d["fire"] != null and g.fy > 6 and g.fy < FH * 0.8 and alive:
				_fire(g.fx, g.fy, g.d["fire"])
				fx.flash(Vector3(g.x, g.z + 8.0, -g.wy), 1.2)
	if g.flash > 0.0:
		g.flash -= dt
	if g.wy < scroll - BEHIND or g.fy > FH + 160.0:
		g.dead = true
		g.escaped = not g.wreck
		if g.node:
			g.node.queue_free()
		if g.extra:
			g.extra.queue_free()


# ======================================================================
# ОГОНЬ ПРОТИВНИКА (fire.py)
# ======================================================================
func _aim(x: float, y: float) -> float:
	var noise: float = lo.get("aim_noise", 0.0)
	return atan2(py - y, px - x) + (rng.randfn(0.0, noise) if noise > 0.0 else 0.0)


func _eshoot(x: float, y: float, ang: float, spd: float, kind := "e_small", dmg := 8.0, accel := 0.0) -> void:
	if not alive:
		return
	var b := Shot.new()
	var s := spd * e_bullet_speed
	b.x = x
	b.y = y
	b.vx = cos(ang) * s
	b.vy = sin(ang) * s
	b.kind = kind
	b.r = EB_R.get(kind, 2.2)
	b.dmg = dmg * float(diff["dmg"])
	b.accel = accel
	ebullets.append(b)


func _fire(x: float, y: float, pattern: String) -> void:
	if not alive:
		return
	var a := _aim(x, y)
	match pattern:
		"aimed1":
			_eshoot(x, y, a, 105)
		"spread3":
			for k in [-1, 0, 1]:
				_eshoot(x, y, a + k * 0.24, 100)
		"spread5":
			for k in range(-2, 3):
				_eshoot(x, y, a + k * 0.2, 95, "e_mid", 10)
		"burst":
			for i in 3:
				_later(i * 0.12, func(): _eshoot(x, y, _aim(x, y), 125, "e_small", 7))
		"fan5":
			for k in range(-2, 3):
				_eshoot(x, y, PI / 2 + k * 0.28, 95, "e_mid", 10)
		"ring":
			var off := rng.randf()
			for k in 12:
				_eshoot(x, y, off + k * TAU / 12.0, 70, "e_mid", 10)
		"ring8":
			var off := rng.randf()
			for k in 8:
				_eshoot(x, y, off + k * TAU / 8.0, 80)
		"needles":
			for k in [-1, 1]:
				_eshoot(x + k * 4, y, a + k * 0.05, 175, "e_needle", 9)
		"shell":
			_eshoot(x, y, a, 85, "e_shell", 12)
		"shell3":
			for k in [-1, 0, 1]:
				_eshoot(x, y, a + k * 0.16, 85, "e_shell", 12)
		"flak":
			for i in 3:
				_later(i * 0.1, func(): _eshoot(x, y, _aim(x, y) + rng.randf_range(-0.12, 0.12), 150, "e_small", 7))
		_:
			_eshoot(x, y, a, 100)


# ======================================================================
# СТОЛКНОВЕНИЯ, УРОН, ОЧКИ (World.collide / on_kill)
# ======================================================================
func _mult(e) -> float:
	var m: float = float(lo["air_mult"]) if e.is_air else float(lo["ground_mult"])
	if not e.is_air and e.armored:
		m *= float(lo["armor_mult"])
	if e.heavy:
		m *= float(lo["big_mult"])
	return m


func _damage(e, v: float) -> void:
	if e.dead or (not e.is_air and e.wreck):
		return
	e.hp -= v
	e.flash = 0.05
	if e.hp <= 0.0:
		_on_kill(e)


func _collide() -> void:
	var targets: Array = []
	for e in enemies:
		if not e.dead:
			targets.append(e)
	for g in ground:
		if not g.dead and not g.wreck and g.fy > -30.0:
			targets.append(g)
	for b in pbullets:
		if b.dead:
			continue
		for e in targets:
			if e.dead or e == b.hit or (not e.is_air and e.wreck):
				continue
			var ex: float = e.x if e.is_air else e.fx
			var ey: float = e.y if e.is_air else e.fy
			var rr: float = e.r + b.r
			if (ex - b.x) * (ex - b.x) + (ey - b.y) * (ey - b.y) < rr * rr:
				_damage(e, b.dmg * _mult(e))
				if rng.randf() < 0.5:
					fx.sparks(field.to_world(b.x, b.y, FLY))
				if b.pierce > 0:
					b.pierce -= 1
					b.hit = e
				else:
					b.dead = true
				break
	if not alive or intro:
		return
	var hr: float = lo["hitbox"]
	for b in ebullets:
		if b.dead:
			continue
		var rr: float = b.r + hr
		if (b.x - px) * (b.x - px) + (b.y - py) * (b.y - py) < rr * rr:
			if roll_t > 0.0:
				continue
			b.dead = true
			if _hit_player(b.dmg):
				fx.explode(field.to_world(px, py, FLY), "tiny")
				break
	for e in enemies:
		var rr: float = e.r * 0.6 + hr
		if not e.dead and (e.x - px) * (e.x - px) + (e.y - py) * (e.y - py) < rr * rr:
			if _hit_player(18.0 * float(diff["dmg"])):
				_damage(e, 40.0)
	for p in pickups:
		if (p.x - px) * (p.x - px) + (p.y - py) * (p.y - py) < 14.0 * 14.0:
			p.dead = true
			_collect(p)


func _ground_blast(x: float, y: float, radius: float, dmg: float) -> void:
	var gp := _ground_point(x, y)
	_ground_hit(gp, radius > 14)
	for g in ground:
		if not g.dead and not g.wreck and (g.fx - x) * (g.fx - x) + (g.fy - y) * (g.fy - y) < (radius + g.r) * (radius + g.r):
			_damage(g, dmg * float(lo["ground_mult"]) * (float(lo["armor_mult"]) if g.armored else 1.0))


func _on_kill(e) -> void:
	kills += 1
	combo = min(combo + 1, 999)
	combo_t = lo["combo_window"]
	max_combo = max(max_combo, combo)
	var mult: int = 1 + min(combo, 30) / 6
	var sc := int(e.d["score"]) * mult
	score += sc
	var ex: float
	var ey: float
	var big: bool = e.heavy
	if e.is_air:
		e.dead = true
		air_kills += 1
		ex = e.x
		ey = e.y
		var wpos := field.to_world(ex, ey, FLY)
		fx.explode(wpos, "mid" if big else "small")
		fx.debris(wpos, Color(0.45, 0.47, 0.5), 6, 1.0)
		if e.node:
			_break_apart(e.node, e.eid, _air_velocity(e.x, e.y, e.vx, e.vy))
			e.node.queue_free()
		if groups.has(str(e.group)):
			groups[str(e.group)] -= 1
			if groups[str(e.group)] <= 0:
				groups.erase(str(e.group))
				_drop("power" if power < int(lo["power_max"]) else "medal", ex, ey)
				_popup("ЗВЕНО УНИЧТОЖЕНО", ex, ey - 20, Color(0.55, 0.86, 1.0))
	else:
		ground_kills += 1
		e.wreck = true
		e.smoke = 4.0
		ex = e.fx
		ey = e.fy
		fx.explode(Vector3(e.x, e.z + 3.0, -e.wy), "big" if e.kind == "fuel" else ("mid" if big else "small"))
		fx.ground_burst(Vector3(e.x, e.z, -e.wy), 1.3 if big else 1.0)
		_make_wreck(e)
		if e.hunt:
			hunt_killed += 1
			_popup("ЦЕЛЬ %d/%d" % [hunt_killed, hunt_need], ex, ey - 24, Color(1.0, 0.86, 0.35), true)
	if mult > 1:
		_popup(str(sc), ex, ey - 12, Color(1.0, 0.82, 0.35))
	var val: float = float(e.d["coins"]) * float(diff["coins"]) * coin_scale
	var n_gold: int = min(8, int(val / 10.0))
	var rest := val - n_gold * 10
	for i in n_gold:
		_drop("coin", ex + rng.randf_range(-6, 6), ey + rng.randf_range(-6, 6), 10)
	if rest >= 3 or n_gold == 0:
		_drop("silver", ex, ey, max(3, int(rest)))
	var dm: float = lo.get("drop_mult", 1.0)
	if rng.randf() < (0.25 if big else 0.05) * dm:
		var r := rng.randf() * 10.0
		var k := "power" if r < 4 else ("repair" if r < 7 else ("strike" if r < 8 else "medal"))
		if k == "power" and power >= int(lo["power_max"]):
			k = "medal"
		_drop(k, ex, ey)


## Подбитая техника: тёмный корпус, сорванная/сбитая набок модель, дым.
func _make_wreck(g: Gnd) -> void:
	var dark := StandardMaterial3D.new()
	dark.vertex_color_use_as_albedo = true
	dark.albedo_color = Color(0.28, 0.25, 0.23)
	for n in [g.node, g.extra]:
		if n == null:
			continue
		for m in n.find_children("*", "MeshInstance3D", true, false):
			(m as MeshInstance3D).material_override = dark
	if g.node:
		g.node.rotation += Vector3(rng.randf_range(-0.25, 0.25), rng.randf_range(-0.6, 0.6), rng.randf_range(-0.25, 0.25))
		g.node.position.y -= 1.0


func _drop(kind: String, x: float, y: float, value := 0) -> void:
	var p := Pick.new()
	p.kind = kind
	p.x = x
	p.y = y
	p.value = value
	p.vx = rng.randf_range(-30, 30)
	p.vy = rng.randf_range(-50, -10)
	p.t = rng.randf()
	pickups.append(p)


func _update_pickup(p: Pick, dt: float) -> void:
	p.t += dt
	var rad: float = lo["magnet"]
	if alive and (p.x - px) * (p.x - px) + (p.y - py) * (p.y - py) < rad * rad:
		var a := atan2(py - p.y, px - p.x)
		p.vx += cos(a) * 260.0 * dt * 6.0
		p.vy += sin(a) * 260.0 * dt * 6.0
		var m := Vector2(p.vx, p.vy).length()
		if m > 260.0:
			p.vx *= 260.0 / m
			p.vy *= 260.0 / m
	else:
		p.vx *= 1.0 - 2.0 * dt
		p.vy += (30.0 - p.vy) * 2.0 * dt
	p.x = clamp(p.x + p.vx * dt, 6.0, FW - 6.0)
	p.y += p.vy * dt
	if p.y > FH + 12:
		p.dead = true


func _collect(p: Pick) -> void:
	match p.kind:
		"coin", "silver":
			coins += p.value * float(lo.get("coin_mult", 1.0))
			score += int(p.value * 5)
		"power":
			if power < int(lo["power_max"]):
				power += 1
				_popup("УСИЛЕНИЕ!", px, py - 20, Color(1.0, 0.47, 0.4))
			else:
				score += 2000
				_popup("+2000", px, py - 20)
		"repair":
			hp = min(float(lo["max_hp"]), hp + float(lo["max_hp"]) * 0.25 * float(lo.get("repair_mult", 1.0)))
			_popup("РЕМОНТ", px, py - 20, Color(0.47, 0.9, 0.47))
		"strike":
			strikes = min(strikes + 1, 9)
			_popup("+АВИАУДАР", px, py - 20, Color(0.47, 0.67, 1.0))
		"medal":
			score += 5000
			_popup("+5000", px, py - 20)
		"crate":
			crates += 1
			_popup("ТРОФЕЙНЫЙ ЯЩИК!", px, py - 20, Color(0.94, 0.78, 0.47))


# ======================================================================
# ЭФФЕКТЫ: КАРТА ВЫСОТ, ОБЛОМКИ, ВОРОНКИ
# ======================================================================
## Высота земли (мировые ед.) и вода по грубой карте из «печи» (level.json → hmap).
func _ground_at(x: float, wy: float) -> Array:
	if _hmap.is_empty():
		return [6.0, false]
	var rows: Array = _hmap["rows"]
	var cell: float = _hmap["cell"]
	var j := int(clamp(wy / cell, 0, rows.size() - 1))
	var row: String = rows[j]
	var i := int(clamp((x - float(_hmap["x0"])) / cell, 0, row.length() - 1))
	var ch := row[i]
	if ch == "w":
		return [2.0 * float(_hmap["voxel"]) * 0.5 + 2.0, true]
	return [int(ch) * float(_hmap["voxel"]), false]


## Точка на земле, которую игрок видит в точке поля (x, y).
func _ground_point(x: float, y: float) -> Vector3:
	var p := field.to_world(x, y, 6.0)
	var g: Array = _ground_at(p.x, -p.z)
	return field.to_world(x, y, float(g[0]))


## Попадание бомбы/авиаудара в землю: взрыв, комья, воронка (или всплеск в воде).
func _ground_hit(p: Vector3, big: bool) -> void:
	var g: Array = _ground_at(p.x, -p.z)
	if g[1]:
		fx.splash(p, 1.2 if big else 0.8)
		return
	fx.explode(p + Vector3(0, 2, 0), "small" if big else "tiny")
	fx.ground_burst(p, 1.2 if big else 0.8)
	_crater(p, big)


func _crater(p: Vector3, big: bool) -> void:
	var sc := _scene("crater_m" if big else "crater_s")
	if sc == null:
		return
	var node := sc.instantiate() as Node3D
	add_child(node)
	VoxelEnv.prepare(node, false)
	node.position = p + Vector3(0, 0.06, 0)
	node.rotation.y = rng.randf() * TAU
	_craters.append([node, -p.z])


func _update_craters() -> void:
	var keep: Array = []
	for c in _craters:
		if float(c[1]) < scroll - BEHIND - 60.0:
			c[0].queue_free()
		else:
			keep.append(c)
	_craters = keep


## Скорость точки поля в мире: движение по полю + прокрутка (поле едет вместе с камерой).
func _air_velocity(x: float, y: float, vx: float, vy: float) -> Vector3:
	var a := field.to_world(x, y, FLY)
	var b := field.to_world(x + vx * 0.1, y + vy * 0.1, FLY)
	return (b - a) / 0.1 + Vector3(0, 0, -scroll_v)


## Самолёт разваливается: фюзеляж, крылья и хвост кувыркаются, дымят и падают.
func _break_apart(plane: Node3D, id: String, vel: Vector3) -> void:
	var path := ASSETS + "planes/%s__parts.glb" % id
	if not _scenes.has(path):
		_scenes[path] = load(path) if ResourceLoader.exists(path) else null
	var sc: PackedScene = _scenes[path]
	if sc == null:
		return
	var inst := sc.instantiate() as Node3D
	add_child(inst)
	VoxelEnv.prepare(inst)
	inst.global_transform = plane.global_transform
	var center := plane.global_position
	for n in inst.find_children("Part_*", "", true, false):
		var part := n as Node3D
		part.reparent(self)
		var out := part.global_position - center
		out.y = 0.0
		var v := vel * 0.6 + out.normalized() * rng.randf_range(10, 24) + Vector3(0, rng.randf_range(4, 14), 0)
		var w := Vector3(rng.randf_range(-4, 4), rng.randf_range(-3, 3), rng.randf_range(-5, 5))
		_parts.append([part, v, w, 0.0, part.name == "Part_body", 0.0])
	inst.queue_free()


func _update_parts(dt: float) -> void:
	var keep: Array = []
	for p in _parts:
		var node: Node3D = p[0]
		var v: Vector3 = p[1]
		var w: Vector3 = p[2]
		v.y -= 70.0 * dt
		v *= 1.0 - 0.3 * dt
		node.global_position += v * dt
		node.rotate(Vector3.RIGHT, w.x * dt)
		node.rotate(Vector3.UP, w.y * dt)
		node.rotate(Vector3.FORWARD, w.z * dt)
		p[1] = v
		p[5] += dt
		p[3] -= dt
		if p[3] <= 0.0:
			p[3] = 0.05 if p[4] else 0.12
			fx.smoke(node.global_position, true)
		var g: Array = _ground_at(node.global_position.x, -node.global_position.z)
		if node.global_position.y <= float(g[0]) + 0.5 or p[5] > 6.0:
			var at := Vector3(node.global_position.x, float(g[0]), node.global_position.z)
			if g[1]:
				fx.splash(at, 1.0 if p[4] else 0.6)
			else:
				fx.explode(at + Vector3(0, 2, 0), "small" if p[4] else "tiny")
				fx.ground_burst(at, 0.9 if p[4] else 0.5)
				if p[4]:
					_crater(at, false)
			node.queue_free()
			continue
		keep.append(p)
	_parts = keep


# ======================================================================
# КОНЕЦ МИССИИ
# ======================================================================
func _success() -> bool:
	return hunt_killed >= hunt_need if hunt_kind != "" else true


## Доля поражённых целей (Objective.ratio) — для «Штурма».
func _ratio() -> float:
	return float(kills) / maxf(1.0, spawned)


func _end_mission() -> void:
	if state in ["clear", "dead"]:
		return
	if _success():
		_set_state("clear")
		banner = ["ЗАДАНИЕ ВЫПОЛНЕНО", "Возвращаемся на базу"]
	else:
		_set_state("dead")
		banner = ["ЗАДАНИЕ ПРОВАЛЕНО", "Цель миссии не достигнута"]
	banner_t = 4.0


func _finish(victory: bool) -> void:
	victory = victory and _success()
	var dmg_frac: float = dmg_total / maxf(1.0, float(lo["max_hp"]))
	var stars := 0
	var bonus := false
	if victory:
		bonus = hunt_killed >= hunt_n if hunt_kind != "" else _ratio() >= 0.6
		stars = 1 + int(bonus) + int(dmg_frac <= 0.5)
	var reward := 0
	if victory:
		reward = int(float(B.get("reward", 2000)) * (0.6 + 0.2 * stars) * float(diff["coins"]))
	var st := {"air": air_kills, "ground": ground_kills, "kills": kills, "best_combo": max_combo}
	if victory and dmg_total <= 0.01:
		st["flawless"] = 1
	result = {"victory": victory, "stars": stars, "score": score, "kills": kills, "ground": ground_kills,
		"combo": max_combo, "coins": int(coins), "reward": reward, "spawned": spawned,
		"ratio": float(kills) / maxf(1.0, spawned + (1 if victory else 0)), "bonus": bonus, "dmg_frac": dmg_frac,
		"mission": mission_id, "time": t, "crates": crates, "stats": st, "plane": player_plane}
	# итоги начисляются сразу (как DebriefScene → progress.apply_result), экран итогов — следом
	if Game.ok:
		Game.last_result = result
		Game.last_summary = Game.apply_result(result)
		_end_t = 1.2


# ======================================================================
# ОТРИСОВКА
# ======================================================================
func _sync_visuals(delta: float) -> void:
	if _player:
		_player.visible = alive and not (invuln > 0.0 and not intro and roll_t <= 0.0 and int(p_t * 20) % 2 == 1)
		_player.global_position = field.to_world(px, py, FLY)
		_player.scale = Vector3.ONE * SPRITE_K * field.k(py, FLY)
		var roll := bank * -0.45
		if roll_t > 0.0:
			roll = roll_dir * -TAU * (0.45 - roll_t) / 0.45
		_player.rotation = Vector3(0.0, 0.0, roll)
	for e in enemies:
		if e.node:
			e.node.global_position = field.to_world(e.x, e.y, FLY + 4.0)
			var yaw := atan2(-e.vx, -e.vy) if abs(e.vx) + abs(e.vy) > 1.0 else PI
			e.node.rotation = Vector3(0.0, lerp_angle(e.node.rotation.y, yaw, min(1.0, delta * 6.0)), e.bank * 0.45)
			e.node.scale = Vector3.ONE * SPRITE_K * field.k(e.y, FLY + 4.0) * (1.08 if e.flash > 0.0 else 1.0)
	for g in ground:
		if g.node and not g.wreck:
			g.node.scale = Vector3.ONE * (1.1 if g.flash > 0.0 else 1.0)
	# снаряды игрока: капсулы вдоль направления полёта
	var n := 0
	for b in pbullets:
		if n >= _pb_mm.instance_count:
			break
		var p := field.to_world(b.x, b.y, FLY)
		var ahead := field.to_world(b.x + b.vx * 0.01, b.y + b.vy * 0.01, FLY)
		var dir := (ahead - p).normalized()
		var kk := field.k(b.y, FLY) * (1.4 if b.kind == "cannon" else 1.0)
		var basis := (Basis(Vector3.UP, atan2(dir.x, dir.z)) * Basis(Vector3.RIGHT, PI / 2.0)).scaled(Vector3(kk, kk, kk))
		_pb_mm.set_instance_transform(n, Transform3D(basis, p))
		n += 1
	_pb_mm.visible_instance_count = n
	n = 0
	for b in ebullets:
		if n >= _eb_mm.instance_count:
			break
		var s: float = b.r * 1.4 * field.k(b.y, FLY)
		_eb_mm.set_instance_transform(n, Transform3D(Basis.from_scale(Vector3(s, s, s)), field.to_world(b.x, b.y, FLY)))
		n += 1
	_eb_mm.visible_instance_count = n
	var nc := 0
	var nb := 0
	for p in pickups:
		var pos := field.to_world(p.x, p.y, FLY - 2.0)
		var pk := field.k(p.y, FLY - 2.0) * 1.3
		if p.kind == "coin" or p.kind == "silver":
			if nc < _coin_mm.instance_count:
				var basis := Basis(Vector3.UP, p.t * 5.0) * Basis(Vector3.RIGHT, PI / 2.0)
				basis = basis.scaled(Vector3.ONE * pk * (0.75 if p.kind == "silver" else 1.0))
				_coin_mm.set_instance_transform(nc, Transform3D(basis, pos))
				_coin_mm.set_instance_color(nc, Color(1.0, 0.78, 0.2) if p.kind == "coin" else Color(0.8, 0.82, 0.85))
				nc += 1
		elif nb < _box_mm.instance_count:
			var col: Color = {"power": Color(0.9, 0.25, 0.2), "repair": Color(0.3, 0.8, 0.3),
				"strike": Color(0.35, 0.55, 0.95), "medal": Color(1.0, 0.8, 0.25), "crate": Color(0.6, 0.42, 0.22)}.get(p.kind, Color.WHITE)
			var bb := Basis(Vector3.UP, p.t * 2.0).rotated(Vector3.RIGHT, 0.4).scaled(Vector3.ONE * pk)
			_box_mm.set_instance_transform(nb, Transform3D(bb, pos))
			_box_mm.set_instance_color(nb, col)
			nb += 1
	_coin_mm.visible_instance_count = nc
	_box_mm.visible_instance_count = nb


func _update_hud() -> void:
	var marks: Array = []
	var k := field.px_per_unit()
	for g in ground:
		if g.hunt and not g.wreck and not g.dead and g.fy > -20 and g.fy < FH + 20:
			marks.append([field.to_screen(g.fx, g.fy), (g.r + 6.0) * k])
	var length: float = level["length"]
	var goal_text := ""
	var goal_frac := 0.0
	if hunt_kind != "":
		goal_text = "%s %d/%d" % [GOAL_NAMES.get(hunt_kind, "ЦЕЛИ"), hunt_killed, hunt_need]
		goal_frac = float(hunt_killed) / maxf(1.0, hunt_need)
	else:
		goal_text = "ПОРАЖЕНО %d%%" % int(_ratio() * 100.0)
		goal_frac = minf(1.0, _ratio() / 0.6)
	hud.d = {
		"t": t, "marks": marks, "popups": popups, "plane_name": str(player_plane).to_upper(),
		"hp": hp, "hp_max": lo["max_hp"], "hp_frac": hp / float(lo["max_hp"]),
		"wep": wep / float(lo["wep_cap"]), "wep_on": wep_on,
		"roll": 1.0 - roll_cd / max(0.01, float(lo["roll_cd"])), "strikes": strikes,
		"power": power, "power_max": lo["power_max"], "fps": int(Engine.get_frames_per_second()),
		"preset": PRESETS[_preset]["name"], "score": score, "coins": int(coins), "kills": kills, "combo": combo,
		"mission": "МИССИЯ %s · %s" % [mission_id, str(level["name"]).to_upper()],
		"goal_name": "ЦЕЛЬ: ОХОТА" if B["type"] == "hunt" else "ЦЕЛЬ: ПРОРЫВ",
		"goal_text": goal_text, "goal_frac": goal_frac,
		"route": clamp(scroll / max(1.0, length - AHEAD - 20.0), 0.0, 1.0),
		"tod": TOD_NAMES.get(level.get("time", "day"), "") + " · " + str(level.get("weather", "")).to_upper(),
		"banner": banner, "banner_t": banner_t, "paused": paused, "result": result,
	}
	hud.queue_redraw()
