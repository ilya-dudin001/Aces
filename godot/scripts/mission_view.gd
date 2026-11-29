extends Node3D
## Этап 1: миссия целиком из чанков с подгрузкой по ходу прокрутки.
##
## Данные — из «печи»: python -m tools.voxel.bake --mission=1-3
##   res://assets/voxel/missions/<id>/level.json + chunk_NNN.glb, модели — props/*.glb.
## Мир: 1 ед. = 1 px старой игры; x от центра поля (игровое поле −144…144),
## y уровня (wy) → −Z, высота → Y. Прокрутка — как World.scroll: level.scroll px/с.
## Управление: стрелки/WASD — самолёт, +/− — скорость прокрутки, R — к началу.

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

var level: Dictionary
var scroll := 0.0
var _base := ""
var _chunks := {}              # индекс → Node3D
var _pending := {}             # индекс → путь
var _meshes := {}              # модель → Mesh
var _prop_mat: StandardMaterial3D
var _rig: Node3D
var _player: Node3D
var _spin: Array[Node3D] = []
var _hud: Label
var _ppos := Vector2.ZERO      # игрок: x и смещение вперёд от нижней позиции


func _ready() -> void:
	_base = ASSETS + "missions/%s/" % mission_id
	var path := _base + "level.json"
	if not FileAccess.file_exists(path):
		push_error("Нет %s: выполните python -m tools.voxel.bake --mission=%s" % [path, mission_id])
		return
	level = JSON.parse_string(FileAccess.get_file_as_string(path))
	var tod: String = level.get("time", "day")
	add_child(VoxelEnv.make_environment(tod))
	VoxelEnv.add_sun(self, tod)
	_prop_mat = VoxelEnv.vertex_material()
	for model in level["models"]:
		var p := ASSETS + "props/%s.glb" % model
		if ResourceLoader.exists(p):
			_meshes[model] = VoxelEnv.first_mesh(load(p))
	_rig = Node3D.new()                 # движется вместе с прокруткой: камера и игрок внутри
	add_child(_rig)
	var cam := Camera3D.new()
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
	_player = _spawn_plane("spitfire")
	_hud = Label.new()
	_hud.position = Vector2(12, 10)
	_hud.add_theme_color_override("font_color", Color.WHITE)
	_hud.add_theme_color_override("font_outline_color", Color.BLACK)
	_hud.add_theme_constant_override("outline_size", 4)
	var ui := CanvasLayer.new()
	add_child(ui)
	ui.add_child(_hud)


func _spawn_plane(id: String) -> Node3D:
	var p := ASSETS + "planes/%s.glb" % id
	if not ResourceLoader.exists(p):
		return null
	var plane := (load(p) as PackedScene).instantiate() as Node3D
	_rig.add_child(plane)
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
	for n in _spin:
		n.rotate_object_local(Vector3.FORWARD, delta * 40.0)
	_stream()
	_hud.text = "Миссия %s «%s» · %s\nпрокрутка %d / %d px · чанков %d (+%d в загрузке) · скорость ×%.1f · FPS %d" % [
		mission_id, level.get("name", ""), level.get("time", ""), int(scroll), int(length), _chunks.size(),
		_pending.size(), speed_mult, int(Engine.get_frames_per_second())]


func _reset() -> void:
	scroll = 0.0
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
	for p in c["props"]:
		var model: String = p[0]
		if not by.has(model):
			by[model] = []
		by[model].append(p)
	for model in by.keys():
		if not _meshes.has(model):
			continue
		var list: Array = by[model]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = _meshes[model]
		mm.instance_count = list.size()
		for k in list.size():
			var p: Array = list[k]
			var s: float = p[5]
			var basis := Basis(Vector3.UP, deg_to_rad(float(p[4]))).scaled(Vector3(s, s, s))
			mm.set_instance_transform(k, Transform3D(basis, Vector3(p[1], p[3], -float(p[2]))))
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = _prop_mat
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		node.add_child(mmi)
	return node
