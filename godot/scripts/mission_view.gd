extends Node3D
## Этап 1: миссия целиком из чанков с подгрузкой по ходу прокрутки.
##
## Данные — из «печи»: python -m tools.voxel.bake --mission=1-3
##   res://assets/voxel/missions/<id>/level.json + chunk_NNN.glb, модели — props/*.glb.
## Мир: 1 ед. = 1 px старой игры; x от центра поля (игровое поле −144…144),
## y уровня (wy) → −Z, высота → Y. Прокрутка — как World.scroll: level.scroll px/с.
## Управление: стрелки/WASD — самолёт, +/− — скорость прокрутки, R — к началу.
## Качество (для поиска узкого места): F1 тени, F2 размытие дальнего плана, F3 сглаживание MSAA,
## F4 свечение, F5 масштаб 3D-рендера 100/75/50 %, F6 объекты (деревья, дома),
## F7 — пресет: низкое / среднее / высокое. «Авто» выбирает низкое на встроенной графике.

const ASSETS := "res://assets/voxel/"
const ALT := 44.0              # высота плоскости полёта над землёй
# в кадр попадает земля примерно от −100 до +230 px от позиции прокрутки (камера 38°, 290, fov 40)
const AHEAD := 360.0           # сколько px держать загруженным впереди
const BEHIND := 128.0          # и позади
const KEEP := 128.0            # запас перед выгрузкой (чтобы чанки не мигали на границе)

@export var mission_id := "1-3"
@export var speed_mult := 1.0
@export var pitch_deg := 38.0
@export var distance := 290.0
@export var fov := 40.0
@export var plane_scale := 1.3
@export_enum("Авто", "Низкое", "Среднее", "Высокое") var quality := 0
## Показывать наземные цели неподвижными моделями (в бою ими управляет battle.gd).
var static_ground := true
## Фоновый режим (главное меню): самолёт летает сам, клавиши и отладочная строка отключены.
var demo := false
var player_plane := "spitfire"

## Замер на Intel HD 520 (1110×940): тени +6 мс, размытие +12 мс, MSAA 2× +8 мс.
## Низкое: тени (атлас 2048), FXAA вместо MSAA, без размытия и свечения, 3D в 75 % с FSR —
## на весь экран встроенная графика упирается в число пикселей.
const PRESETS := [
	{"name": "низкое", "shadows": true, "atlas": 2048, "dof": false, "msaa": false, "glow": false, "scale": 0.75},
	{"name": "среднее", "shadows": true, "atlas": 4096, "dof": false, "msaa": true, "glow": true, "scale": 1.0},
	{"name": "высокое", "shadows": true, "atlas": 4096, "dof": true, "msaa": true, "glow": true, "scale": 1.0},
]

var level: Dictionary
var scroll := 0.0
var _base := ""
var _chunks := {}              # индекс → Node3D
var _pending := {}             # индекс → путь
var _meshes := {}              # модель → Mesh
var _shadow_meshes := {}       # модель → грубая копия только для теней (деревья, кусты)
var _prop_mat: StandardMaterial3D
var _rig: Node3D
var _player: Node3D
var _spin: Array[Node3D] = []
var _hud: Label
var _ppos := Vector2.ZERO      # игрок: x и смещение вперёд от нижней позиции
var _env: WorldEnvironment
var _sun: DirectionalLight3D
var _cam: Camera3D
var _props_visible := true
var _fps_avg := 0.0
var _preset := 0
## Облака: число по погоде миссии, высота — над плоскостью полёта.
const CLOUDS := {"clear": 3, "cloudy": 8, "storm": 7, "rain": 6, "fog": 3, "snow": 5, "sand": 0}
var _clouds: Array = []        # [узел, материал, скорость сноса]
var _cloud_scenes: Array = []
var _cloud_rng := RandomNumberGenerator.new()


func _ready() -> void:
	_base = ASSETS + "missions/%s/" % mission_id
	var path := _base + "level.json"
	if not FileAccess.file_exists(path):
		push_error("Нет %s: выполните python -m tools.voxel.bake --mission=%s" % [path, mission_id])
		return
	level = JSON.parse_string(FileAccess.get_file_as_string(path))
	# пропорции кадра 1110×940: на широком экране по бокам поля (будущие панели интерфейса).
	# Задаём здесь, а не только в project.godot: открытый редактор держит старые настройки проекта.
	var win := get_tree().root
	win.content_scale_size = Vector2i(1110, 940)
	win.content_scale_mode = Window.CONTENT_SCALE_MODE_CANVAS_ITEMS
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	var tod: String = level.get("time", "day")
	_env = VoxelEnv.make_environment(tod)
	add_child(_env)
	_sun = VoxelEnv.add_sun(self, tod)
	_prop_mat = VoxelEnv.vertex_material()
	for model in level["models"]:
		var p := ASSETS + "props/%s.glb" % model
		if ResourceLoader.exists(p):
			_meshes[model] = VoxelEnv.first_mesh(load(p))
		var sp := ASSETS + "props/%s__shadow.glb" % model
		if ResourceLoader.exists(sp):
			_shadow_meshes[model] = VoxelEnv.first_mesh(load(sp))
	_rig = Node3D.new()                 # движется вместе с прокруткой: камера и игрок внутри
	add_child(_rig)
	var cam := Camera3D.new()
	_cam = cam
	cam.fov = fov
	cam.far = 2000.0
	var attrs := CameraAttributesPractical.new()
	attrs.dof_blur_far_enabled = true
	attrs.dof_blur_far_distance = 330.0
	attrs.dof_blur_far_transition = 140.0
	attrs.dof_blur_amount = 0.1
	cam.attributes = attrs
	_rig.add_child(cam)
	var target := Vector3(0.0, ALT * 0.6, 0.0)
	var pr := deg_to_rad(pitch_deg)
	cam.look_at_from_position(target + Vector3(0.0, distance * cos(pr), distance * sin(pr)), target)
	cam.current = true
	_player = _spawn_plane(player_plane)
	_cloud_rng.seed = hash(mission_id)
	for i in 4:
		var cp := ASSETS + "props/cloud_%d.glb" % i
		if ResourceLoader.exists(cp):
			_cloud_scenes.append(load(cp))
	if quality == 0:
		var integrated := RenderingServer.get_video_adapter_type() == RenderingDevice.DEVICE_TYPE_INTEGRATED_GPU
		_apply_preset(0 if integrated else 2)
	else:
		_apply_preset(quality - 1)
	_hud = Label.new()
	_hud.position = Vector2(12, 10)
	_hud.add_theme_color_override("font_color", Color.WHITE)
	_hud.add_theme_color_override("font_outline_color", Color.BLACK)
	_hud.add_theme_constant_override("outline_size", 4)
	var ui := CanvasLayer.new()
	add_child(ui)
	ui.add_child(_hud)


func _spawn_plane(id: String, parent: Node = null) -> Node3D:
	var p := ASSETS + "planes/%s.glb" % id
	if not ResourceLoader.exists(p):
		return null
	var plane := (load(p) as PackedScene).instantiate() as Node3D
	(parent if parent else _rig).add_child(plane)
	VoxelEnv.prepare(plane)
	plane.scale = Vector3.ONE * plane_scale
	for n in plane.find_children("Prop*", "", true, false):
		var hub := n as Node3D
		_spin.append(hub)
		var disc := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 6.0
		cm.bottom_radius = 6.0
		cm.height = 0.05
		disc.mesh = cm
		disc.rotation = Vector3(PI / 2, 0, 0)
		var dm := StandardMaterial3D.new()
		dm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		dm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		dm.albedo_color = Color(0.92, 0.9, 0.85, 0.22)
		disc.material_override = dm
		disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		hub.add_child(disc)
	return plane


func _process(delta: float) -> void:
	if level.is_empty():
		return
	if demo:
		_demo_tick(delta)
		return
	if Input.is_key_pressed(KEY_R):
		_reset()
	if Input.is_action_just_pressed("ui_page_up") or Input.is_key_pressed(KEY_EQUAL):
		speed_mult = min(8.0, speed_mult + delta * 2.0)
	if Input.is_key_pressed(KEY_MINUS):
		speed_mult = max(0.0, speed_mult - delta * 2.0)
	var length: float = level["length"]
	scroll += float(level["scroll"]) * speed_mult * delta
	if scroll > length - AHEAD:
		_reset()
	_rig.position = Vector3(0.0, 0.0, -scroll)
	# игрок: поле −144…144 по x, вперёд/назад в пределах экрана
	var v := Input.get_vector("ui_left", "ui_right", "ui_up", "ui_down")
	_ppos += Vector2(v.x, -v.y) * 140.0 * delta
	_ppos.x = clamp(_ppos.x, -144.0 + 18.0, 144.0 - 18.0)
	_ppos.y = clamp(_ppos.y, -10.0, 140.0)
	if _player:
		_player.position = Vector3(_ppos.x, ALT + 6.0, 66.0 - _ppos.y)
		_player.rotation = Vector3(0, 0, lerp(_player.rotation.z, -v.x * 0.45, min(1.0, delta * 6.0)))
	_spin_props(delta)
	_stream()
	_update_clouds(delta)
	_update_debug_hud()


## Облака держатся в окне подгрузки; новые появляются впереди. Внизу кадра,
## где летает игрок, облака прозрачнее, чтобы не закрывать бой.
func _update_clouds(delta: float) -> void:
	if _cloud_scenes.is_empty():
		return
	var want: int = CLOUDS.get(str(level.get("weather", "clear")), 4)
	var keep: Array = []
	for c in _clouds:
		var node: Node3D = c[0]
		node.position.x += float(c[2]) * delta
		if -node.position.z < scroll - BEHIND - 120.0:
			node.queue_free()
			continue
		var sp := _cam.unproject_position(node.global_position)
		var h := get_viewport().get_visible_rect().size.y
		var mat: StandardMaterial3D = c[1]
		mat.albedo_color.a = lerp(0.85, 0.3, clamp((sp.y / h - 0.45) / 0.4, 0.0, 1.0))
		keep.append(c)
	_clouds = keep
	while _clouds.size() < want:
		var first := _clouds.is_empty() and scroll < 1.0
		var wy := scroll + (_cloud_rng.randf_range(-BEHIND, AHEAD + 250.0) if first else AHEAD + _cloud_rng.randf_range(60.0, 300.0))
		var node := (_cloud_scenes[_cloud_rng.randi() % _cloud_scenes.size()] as PackedScene).instantiate() as Node3D
		add_child(node)
		var mat := VoxelEnv.vertex_material()
		mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		mat.albedo_color = Color(1, 1, 1, 0.85)
		for m in node.find_children("*", "MeshInstance3D", true, false):
			(m as MeshInstance3D).material_override = mat
		node.position = Vector3(_cloud_rng.randf_range(-230.0, 230.0), ALT + 40.0 + _cloud_rng.randf_range(0.0, 30.0), -wy)
		node.rotation.y = _cloud_rng.randf() * TAU
		node.scale = Vector3.ONE * _cloud_rng.randf_range(1.0, 1.6)
		_clouds.append([node, mat, _cloud_rng.randf_range(-4.0, 4.0)])


func _demo_tick(delta: float) -> void:
	scroll += float(level["scroll"]) * delta
	if scroll > float(level["length"]) - AHEAD:
		_reset()
	_rig.position = Vector3(0.0, 0.0, -scroll)
	var tt := Time.get_ticks_msec() / 1000.0
	if _player:
		_player.position = Vector3(sin(tt * 0.4) * 60.0, ALT + 6.0, 40.0 + sin(tt * 0.23) * 20.0)
		_player.rotation = Vector3(0, 0, -cos(tt * 0.4) * 0.35)
	_spin_props(delta)
	_stream()
	_update_clouds(delta)
	_hud.visible = false


func _spin_props(delta: float) -> void:
	var alive: Array[Node3D] = []
	for n in _spin:
		if is_instance_valid(n):
			n.rotate_object_local(Vector3.FORWARD, delta * 40.0)
			alive.append(n)
	_spin = alive


func _update_debug_hud() -> void:
	var length: float = level["length"]
	_fps_avg = lerp(_fps_avg, Engine.get_frames_per_second(), 0.1)
	var tris := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME)
	var calls := RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME)
	var vp := get_viewport()
	_hud.text = ("Миссия %s «%s» · %s\nпрокрутка %d / %d px · чанков %d (+%d в загрузке) · скорость ×%.1f\n"
		+ "FPS %d · треугольников %d тыс. · вызовов отрисовки %d · %s · %s · 3D %d×%d\n"
		+ "F7 качество: %s · F1 тени %s · F2 размытие %s · F3 сглаживание %s · F4 свечение %s · F5 рендер %d%% · F6 объекты %s") % [
		mission_id, level.get("name", ""), level.get("time", ""), int(scroll), int(length), _chunks.size(),
		_pending.size(), speed_mult, int(_fps_avg), int(tris / 1000), calls, RenderingServer.get_video_adapter_name(),
		str(ProjectSettings.get_setting("rendering/renderer/rendering_method", "?")),
		int(_px().x * vp.scaling_3d_scale), int(_px().y * vp.scaling_3d_scale),
		PRESETS[_preset]["name"], _on(_sun.shadow_enabled),
		_on((_cam.attributes as CameraAttributesPractical).dof_blur_far_enabled), _aa_name(vp),
		_on(_env.environment.glow_enabled), int(vp.scaling_3d_scale * 100), _on(_props_visible)]


## Сколько реальных пикселей занимает кадр (окно растягивается с сохранением пропорций 1110×940).
func _px() -> Vector2:
	var base := get_viewport().get_visible_rect().size
	var win := Vector2(DisplayServer.window_get_size())
	var k: float = min(win.x / base.x, win.y / base.y)
	return base * k


func _on(v: bool) -> String:
	return "вкл" if v else "выкл"


func _aa_name(vp: Viewport) -> String:
	if vp.msaa_3d != Viewport.MSAA_DISABLED:
		return "MSAA"
	return "FXAA" if vp.screen_space_aa == Viewport.SCREEN_SPACE_AA_FXAA else "выкл"


func _apply_preset(i: int) -> void:
	_preset = i
	var p: Dictionary = PRESETS[i]
	var vp := get_viewport()
	_sun.shadow_enabled = p["shadows"]
	RenderingServer.directional_shadow_atlas_set_size(p["atlas"], true)
	(_cam.attributes as CameraAttributesPractical).dof_blur_far_enabled = p["dof"]
	vp.msaa_3d = Viewport.MSAA_2X if p["msaa"] else Viewport.MSAA_DISABLED
	vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED if p["msaa"] else Viewport.SCREEN_SPACE_AA_FXAA
	_env.environment.glow_enabled = p["glow"]
	_set_scale(p["scale"])


## Масштаб 3D-рендера; ниже 100 % — с повышением резкости FSR.
func _set_scale(k: float) -> void:
	var vp := get_viewport()
	vp.scaling_3d_scale = k
	vp.scaling_3d_mode = Viewport.SCALING_3D_MODE_FSR if k < 0.99 else Viewport.SCALING_3D_MODE_BILINEAR


func _unhandled_input(event: InputEvent) -> void:
	var k := event as InputEventKey
	if k == null or not k.pressed or k.echo:
		return
	var vp := get_viewport()
	match k.keycode:
		KEY_F1:
			_sun.shadow_enabled = not _sun.shadow_enabled
		KEY_F2:
			var a := _cam.attributes as CameraAttributesPractical
			a.dof_blur_far_enabled = not a.dof_blur_far_enabled
		KEY_F3:   # MSAA → FXAA → выкл
			if vp.msaa_3d != Viewport.MSAA_DISABLED:
				vp.msaa_3d = Viewport.MSAA_DISABLED
				vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
			elif vp.screen_space_aa == Viewport.SCREEN_SPACE_AA_FXAA:
				vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_DISABLED
			else:
				vp.msaa_3d = Viewport.MSAA_2X
		KEY_F4:
			_env.environment.glow_enabled = not _env.environment.glow_enabled
		KEY_F5:
			_set_scale(0.75 if vp.scaling_3d_scale > 0.9 else (0.5 if vp.scaling_3d_scale > 0.6 else 1.0))
		KEY_F7:
			_apply_preset((_preset + 1) % PRESETS.size())
		KEY_F6:
			_props_visible = not _props_visible
			for c in _chunks.values():
				for n in c.get_children():
					if n is MultiMeshInstance3D:
						n.visible = _props_visible


func _reset() -> void:
	scroll = 0.0
	for c in _clouds:
		c[0].queue_free()
	_clouds.clear()
	for k in _chunks.keys():
		_chunks[k].queue_free()
	_chunks.clear()


## Держим загруженными чанки в окне [scroll − BEHIND, scroll + AHEAD]; грузим в фоне.
func _stream() -> void:
	var chunks: Array = level["chunks"]
	var lo := scroll - BEHIND
	var hi := scroll + AHEAD
	for i in chunks.size():
		var c: Dictionary = chunks[i]
		var y0: float = c["y0"]
		var y1: float = c["y1"]
		var want := y1 > lo and y0 < hi
		if want and not _chunks.has(i) and not _pending.has(i):
			var path: String = _base + c["file"]
			if ResourceLoader.load_threaded_request(path) == OK:
				_pending[i] = path
		elif _chunks.has(i) and (y1 < lo - KEEP or y0 > hi + KEEP):
			_chunks[i].queue_free()
			_chunks.erase(i)
	for i in _pending.keys():
		var path: String = _pending[i]
		var st := ResourceLoader.load_threaded_get_status(path)
		if st == ResourceLoader.THREAD_LOAD_LOADED:
			var scene := ResourceLoader.load_threaded_get(path) as PackedScene
			_pending.erase(i)
			var y0: float = chunks[i]["y0"]
			var y1: float = chunks[i]["y1"]
			if y1 > lo - KEEP and y0 < hi + KEEP:
				_chunks[i] = _build_chunk(scene, chunks[i])
		elif st == ResourceLoader.THREAD_LOAD_FAILED or st == ResourceLoader.THREAD_LOAD_INVALID_RESOURCE:
			push_error("Не удалось загрузить " + path)
			_pending.erase(i)


## Местность чанка + объекты: по одному MultiMesh на модель.
func _build_chunk(scene: PackedScene, c: Dictionary) -> Node3D:
	var node := Node3D.new()
	add_child(node)
	var terrain := scene.instantiate()
	node.add_child(terrain)
	VoxelEnv.prepare(terrain, false)
	var by := {}
	var items: Array = c["props"].duplicate()
	if static_ground:
		for g in level.get("ground", []):
			var wy: float = g["wy"]
			if g["model"] and wy >= float(c["y0"]) and wy < float(c["y1"]):
				if g["extra"]:
					items.append([g["extra"], g["x"], wy, g["z"], 0.0, 1.0])
				items.append([g["model"], g["x"], wy, float(g["z"]) + (0.5 if g["extra"] else 0.0), g["yaw"], g["scale"]])
	for p in items:
		var model: String = p[0]
		if not by.has(model):
			by[model] = []
		by[model].append(p)
	for model in by.keys():
		if not _meshes.has(model):
			continue
		var list: Array = by[model]
		var xf: Array[Transform3D] = []
		for p in list:
			var sc: float = p[5]
			var basis := Basis(Vector3.UP, deg_to_rad(float(p[4]))).scaled(Vector3(sc, sc, sc))
			xf.append(Transform3D(basis, Vector3(p[1], p[3], -float(p[2]))))
		# у деревьев тень отбрасывает грубая копия: сама крона в карту теней не рисуется
		var proxy: Mesh = _shadow_meshes.get(model)
		node.add_child(_multimesh(_meshes[model], xf, GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if proxy
			else GeometryInstance3D.SHADOW_CASTING_SETTING_ON))
		if proxy:
			node.add_child(_multimesh(proxy, xf, GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY))
	return node


func _multimesh(mesh: Mesh, xf: Array[Transform3D], shadows: GeometryInstance3D.ShadowCastingSetting) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = mesh
	mm.instance_count = xf.size()
	for k in xf.size():
		mm.set_instance_transform(k, xf[k])
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = _prop_mat
	mmi.cast_shadow = shadows
	mmi.visible = _props_visible
	return mmi
