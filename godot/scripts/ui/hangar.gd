extends Node3D
## Ангар (перенос scenes/hangar.py → HangarScene): самолёт на стенде в 3D, список, покупка и выбор.
## Исследования, модули, оснащение и окраски — следующие экраны (этапы 4б и 4в).

const ASSETS := "res://assets/voxel/"

var sel := 0
var _ids: Array = []
var _model: Node3D
var _stand: Node3D
var _list: VBoxContainer
var _info: VBoxContainer
var _buttons: Array = []
var _spin := []
var _t := 0.0


func _ready() -> void:
	var win := get_tree().root
	win.content_scale_size = Vector2i(1110, 940)
	win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	_build_world()
	for p in Game.D["planes"]:
		_ids.append(p["id"])
	sel = maxi(0, _ids.find(Game.selected()))
	var ui := UiKit.root(self)
	var title := UiKit.label("АНГАР", 34, UiKit.YELLOW)
	title.position = Vector2(24, 16)
	title.size = Vector2(400, 50)
	ui.add_child(title)
	_list = UiKit.card(ui, Rect2(20, 76, 250, 844), UiKit.DARK, 10)
	for i in _ids.size():
		var b := UiKit.button("", _pick.bind(i), 17, 58)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_list.add_child(b)
		_buttons.append(b)
	_info = UiKit.card(ui, Rect2(780, 76, 310, 844), UiKit.DARK, 14)
	_refresh()
	(_buttons[sel] as Button).grab_focus()


func _build_world() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.16, 0.17, 0.15)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.75, 0.75, 0.7)
	env.ambient_light_energy = 0.55
	env.tonemap_mode = Environment.TONE_MAPPER_ACES
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.92, 0.8)
	sun.light_energy = 1.3
	sun.shadow_enabled = true
	add_child(sun)
	sun.look_at_from_position(Vector3(-60, 120, 80), Vector3.ZERO)
	var lamp := OmniLight3D.new()
	lamp.light_color = Color(1.0, 0.85, 0.6)
	lamp.light_energy = 2.0
	lamp.omni_range = 140.0
	lamp.position = Vector3(30, 70, 30)
	add_child(lamp)
	# бетонный пол с разметкой стоянки
	var floor_mat := StandardMaterial3D.new()
	floor_mat.albedo_color = Color(0.36, 0.37, 0.34)
	floor_mat.roughness = 0.95
	_add_box(Vector3(600, 2, 600), Vector3(0, -1, 0), floor_mat)
	var line_mat := StandardMaterial3D.new()
	line_mat.albedo_color = Color(0.85, 0.7, 0.25)
	for k in [-1, 1]:
		_add_box(Vector3(1.5, 0.2, 120), Vector3(k * 34, 0.05, 0), line_mat)
	_add_box(Vector3(70, 0.2, 1.5), Vector3(0, 0.05, -50), line_mat)
	# стенд
	var stand_mat := StandardMaterial3D.new()
	stand_mat.albedo_color = Color(0.25, 0.27, 0.22)
	var cyl := CylinderMesh.new()
	cyl.top_radius = 26.0
	cyl.bottom_radius = 28.0
	cyl.height = 3.0
	var st := MeshInstance3D.new()
	st.mesh = cyl
	st.material_override = stand_mat
	st.position = Vector3(0, 1.5, 0)
	add_child(st)
	_stand = Node3D.new()
	_stand.position = Vector3(0, 12, 0)
	add_child(_stand)
	# бочки и ящики по сторонам
	var drum_mat := StandardMaterial3D.new()
	drum_mat.albedo_color = Color(0.32, 0.36, 0.22)
	var crate_mat := StandardMaterial3D.new()
	crate_mat.albedo_color = Color(0.52, 0.4, 0.24)
	for i in 4:
		var d := CylinderMesh.new()
		d.top_radius = 2.6
		d.bottom_radius = 2.6
		d.height = 7.0
		var mi := MeshInstance3D.new()
		mi.mesh = d
		mi.material_override = drum_mat
		mi.position = Vector3(-62 + (i % 2) * 6, 3.5, -20 + int(i / 2) * 6)
		add_child(mi)
	_add_box(Vector3(10, 7, 8), Vector3(60, 3.5, -16), crate_mat)
	_add_box(Vector3(8, 6, 8), Vector3(64, 3, -6), crate_mat)
	_add_box(Vector3(7, 5, 7), Vector3(61, 9, -14), crate_mat)
	var cam := Camera3D.new()
	cam.fov = 40.0
	add_child(cam)
	cam.look_at_from_position(Vector3(0, 70, 115), Vector3(0, 6, 0))
	cam.current = true


func _add_box(sz: Vector3, pos: Vector3, mat: Material) -> void:
	var bm := BoxMesh.new()
	bm.size = sz
	var mi := MeshInstance3D.new()
	mi.mesh = bm
	mi.material_override = mat
	mi.position = pos
	add_child(mi)


func _show_model() -> void:
	if _model:
		_model.queue_free()
	_spin.clear()
	var path := ASSETS + "planes/%s.glb" % _ids[sel]
	if not ResourceLoader.exists(path):
		return
	_model = (load(path) as PackedScene).instantiate() as Node3D
	_stand.add_child(_model)
	VoxelEnv.prepare(_model)
	_model.scale = Vector3.ONE * 1.6
	for n in _model.find_children("Prop*", "", true, false):
		_spin.append(n)


func _process(delta: float) -> void:
	_t += delta
	if _model:
		_model.rotation.y = _t * 0.35
		_model.position.y = sin(_t * 1.4) * 0.8
	for n in _spin:
		if is_instance_valid(n):
			(n as Node3D).rotate_object_local(Vector3.FORWARD, delta * 6.0)


func _pick(i: int) -> void:
	if i == sel:
		_action()
		return
	sel = i
	_refresh()


func _refresh() -> void:
	for i in _ids.size():
		var p: Dictionary = Game.plane_by_id[_ids[i]]
		var tag := ""
		if _ids[i] == Game.selected():
			tag = "В БОЮ"
		elif Game.owns(_ids[i]):
			tag = "есть"
		elif Game.plane_researched(_ids[i]):
			tag = UiKit.money(int(p["price"]))
		else:
			tag = "не изучен"
		(_buttons[i] as Button).text = "%s\n   эпоха %d · %s" % [p["short"], int(p["tree"]["col"]) + 1, tag]
	_show_model()
	for c in _info.get_children():
		_info.remove_child(c)
		c.queue_free()
	var pid: String = _ids[sel]
	var p: Dictionary = Game.plane_by_id[pid]
	_info.add_child(UiKit.label(p["short"], 30, UiKit.YELLOW))
	_info.add_child(UiKit.label("%s · %s · эпоха %d" % [p["name"], p["nation"], int(p["tree"]["col"]) + 1], 15, UiKit.GREY))
	_info.add_child(UiKit.label(p["desc"], 16))
	_info.add_child(UiKit.label("ОСОБЕННОСТЬ: " + str(p["trait"]).to_upper(), 17, UiKit.YELLOW))
	_info.add_child(UiKit.label(p["trait_desc"], 15))
	var owned := Game.owns(pid)
	var lo: Dictionary = Game.loadout(pid) if owned else {}
	var rows := [
		["Броня", float(p["hp"]), float(lo.get("max_hp", p["hp"])), 220.0],
		["Скорость", float(p["speed"]), float(lo.get("speed", p["speed"])), 180.0],
		["Огневая мощь", float(p["dmg"]) * float(p["rof"]), float(lo.get("dmg", p["dmg"])) * float(lo.get("rof", p["rof"])), 230.0],
		["Скорострельность", float(p["rof"]), float(lo.get("rof", p["rof"])), 15.0],
		["Манёвренность", float(p["agility"]) * 100.0, float(p["agility"]) * 100.0, 140.0],
	]
	for r in rows:
		var h := HBoxContainer.new()
		var name_l := UiKit.label(r[0], 15, UiKit.GREY)
		name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		h.add_child(name_l)
		var val := "%d" % int(r[2]) if r[2] == r[1] else "%d+%d" % [int(r[1]), int(r[2] - r[1])]
		h.add_child(UiKit.label(val, 15, UiKit.GREEN if r[2] > r[1] else UiKit.WHITE))
		_info.add_child(h)
		var bar := ProgressBar.new()
		bar.max_value = r[3]
		bar.value = r[2]
		bar.show_percentage = false
		bar.custom_minimum_size = Vector2(0, 10)
		_info.add_child(bar)
	_info.add_child(UiKit.label("ОРУЖИЕ: " + str(Game.D["gun_names"][p["gun"]]), 15))
	_info.add_child(UiKit.label("СПЕЦ: " + str(Game.D["special_names"][p["special"]]), 15))
	var sp := Control.new()
	sp.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_info.add_child(sp)
	_info.add_child(UiKit.label("МОНЕТЫ: " + UiKit.money(Game.coins()), 18, UiKit.YELLOW))
	var act := UiKit.button(_action_text(pid), _action, 20, 54)
	act.disabled = not owned and not Game.plane_researched(pid)
	if owned and pid == Game.selected():
		act.disabled = true
	_info.add_child(act)
	if not owned and not Game.plane_researched(pid):
		var par := ""
		for pr in p["tree"]["parents"]:
			par += ("" if par == "" else " или ") + str(Game.plane_by_id[pr[0]]["short"])
		_info.add_child(UiKit.label("Изучается с %s (экран исследований — этап 4б)." % par, 14, UiKit.GREY))
	_info.add_child(UiKit.button("НАЗАД", _back, 18, 44))


func _action_text(pid: String) -> String:
	if Game.owns(pid):
		return "ВЫБРАН" if pid == Game.selected() else "В БОЙ НА НЁМ"
	if Game.plane_researched(pid):
		return "КУПИТЬ  " + UiKit.money(int(Game.plane_by_id[pid]["price"]))
	return "НЕ ИЗУЧЕН"


func _action() -> void:
	var pid: String = _ids[sel]
	if Game.owns(pid):
		Game.S["selected"] = pid
		Game.write()
	elif Game.plane_researched(pid) and Game.spend(int(Game.plane_by_id[pid]["price"])):
		(Game.S["planes"] as Array).append(pid)
		Game.S["selected"] = pid
		Game.write()
	_refresh()


func _back() -> void:
	get_tree().change_scene_to_file(Game.return_scene)


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("ui_cancel"):
		_back()
