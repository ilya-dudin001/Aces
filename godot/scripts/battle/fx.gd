class_name BattleFx
extends Node3D
## Эффекты боя из кубиков: взрывы, дым, обломки, искры попаданий, вспышки выстрелов.
## Все частицы — один MultiMesh (один вызов отрисовки), обновляются здесь же.

const MAX := 2400

var _mm: MultiMesh
var _p: Array = []        # [позиция, скорость, жизнь, длительность, размер, цвет начала, цвет конца, гравитация, вращение]
var _rng := RandomNumberGenerator.new()


func _ready() -> void:
	_rng.seed = 11
	var box := BoxMesh.new()
	box.size = Vector3.ONE
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.vertex_color_use_as_albedo = true
	_mm = MultiMesh.new()
	_mm.transform_format = MultiMesh.TRANSFORM_3D
	_mm.use_colors = true
	_mm.mesh = box
	_mm.instance_count = MAX
	_mm.visible_instance_count = 0
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = _mm
	mmi.material_override = mat
	mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mmi)


func _add(pos: Vector3, vel: Vector3, life: float, size: float, c0: Color, c1: Color, grav := 0.0) -> void:
	if _p.size() >= MAX:
		return
	_p.append([pos, vel, 0.0, life, size, c0, c1, grav, Vector3(_rng.randf() * 3, _rng.randf() * 3, _rng.randf() * 3)])


func _rand_dir() -> Vector3:
	return Vector3(_rng.randf_range(-1, 1), _rng.randf_range(-0.4, 1), _rng.randf_range(-1, 1)).normalized()


## Взрыв: горячее ядро, оранжевая оболочка, тёмный дым и обломки. size: tiny/small/mid/big.
func explode(pos: Vector3, size := "small") -> void:
	var k: float = {"tiny": 0.5, "small": 1.0, "mid": 1.6, "big": 2.6}.get(size, 1.0)
	var n := int(18 * k)
	for i in n:
		var d := _rand_dir()
		var sp := _rng.randf_range(10, 34) * k
		_add(pos + d * _rng.randf() * 3 * k, d * sp, _rng.randf_range(0.25, 0.5), _rng.randf_range(1.6, 3.4) * k,
			Color(1.0, 0.95, 0.7), Color(1.0, 0.45, 0.1))
	for i in int(10 * k):
		var d := _rand_dir()
		_add(pos + d * 4 * k, d * _rng.randf_range(3, 10) + Vector3(0, 8, 0), _rng.randf_range(0.8, 1.5),
			_rng.randf_range(2.0, 4.0) * k, Color(0.3, 0.28, 0.26), Color(0.15, 0.14, 0.13))
	debris(pos, Color(0.2, 0.18, 0.16), int(8 * k), k)


## Взрыв на земле: огонь, комья земли по дуге и столб пыли.
func ground_burst(pos: Vector3, k := 1.0) -> void:
	for i in int(12 * k):
		var d := _rand_dir()
		d.y = abs(d.y) + 0.3
		_add(pos + Vector3(0, 1, 0), d * _rng.randf_range(8, 22) * k, _rng.randf_range(0.25, 0.45),
			_rng.randf_range(1.6, 3.0) * k, Color(1.0, 0.9, 0.6), Color(0.95, 0.4, 0.1))
	for i in int(14 * k):
		var d := _rand_dir()
		d.y = abs(d.y) * 1.5 + 0.6
		_add(pos, d.normalized() * _rng.randf_range(18, 40) * k, _rng.randf_range(0.6, 1.0),
			_rng.randf_range(0.8, 1.6) * k, Color(0.36, 0.27, 0.18), Color(0.25, 0.19, 0.13), -80.0)
	for i in int(8 * k):
		_add(pos + _rand_dir() * 3 * k, Vector3(_rng.randf_range(-3, 3), _rng.randf_range(6, 12), _rng.randf_range(-3, 3)),
			_rng.randf_range(0.9, 1.6), _rng.randf_range(2.5, 4.5) * k, Color(0.55, 0.48, 0.38), Color(0.42, 0.38, 0.32))


## Всплеск на воде: белые и голубые кубы вверх и в стороны.
func splash(pos: Vector3, k := 1.0) -> void:
	for i in int(22 * k):
		var a := _rng.randf() * TAU
		var v := Vector3(cos(a) * _rng.randf_range(4, 14), _rng.randf_range(16, 34), sin(a) * _rng.randf_range(4, 14)) * k
		var c := Color(0.92, 0.96, 1.0) if i % 3 else Color(0.55, 0.75, 0.9)
		_add(pos, v, _rng.randf_range(0.6, 1.0), _rng.randf_range(0.9, 1.8) * k, c, Color(0.7, 0.82, 0.9), -70.0)


## Обломки, разлетающиеся по дуге и падающие.
func debris(pos: Vector3, col: Color, n := 8, k := 1.0) -> void:
	for i in n:
		var d := _rand_dir()
		_add(pos, d * _rng.randf_range(20, 46) * k + Vector3(0, 18, 0), _rng.randf_range(0.6, 1.1),
			_rng.randf_range(0.8, 1.8) * k, col, col.darkened(0.5), -90.0)


## Дым (горящая цель, подбитый самолёт).
func smoke(pos: Vector3, dark := true) -> void:
	var c := Color(0.22, 0.21, 0.2) if dark else Color(0.75, 0.75, 0.72)
	_add(pos + _rand_dir() * 1.5, Vector3(_rng.randf_range(-2, 2), 9, _rng.randf_range(-2, 2)), _rng.randf_range(0.7, 1.2),
		_rng.randf_range(1.6, 2.6), c, c.darkened(0.3))


## Искры попадания.
func sparks(pos: Vector3) -> void:
	for i in 3:
		var d := _rand_dir()
		_add(pos, d * _rng.randf_range(14, 30), 0.18, 0.7, Color(1.0, 0.95, 0.6), Color(1.0, 0.6, 0.2))


## Вспышка выстрела / зенитки.
func flash(pos: Vector3, k := 1.0) -> void:
	_add(pos, Vector3.ZERO, 0.08, 3.0 * k, Color(1.0, 0.95, 0.7), Color(1.0, 0.7, 0.3))


func clear() -> void:
	_p.clear()


func _process(delta: float) -> void:
	var keep: Array = []
	var n := 0
	for q in _p:
		q[2] += delta
		if q[2] >= q[3]:
			continue
		q[1].y += q[7] * delta
		q[0] += q[1] * delta
		q[1] *= 1.0 - 1.5 * delta
		var f: float = q[2] / q[3]
		var s: float = q[4] * (1.0 - 0.6 * f)
		var r: Vector3 = q[8] * (1.0 + q[2] * 4.0)
		var b := Basis.from_euler(r).scaled(Vector3(s, s, s))
		_mm.set_instance_transform(n, Transform3D(b, q[0]))
		_mm.set_instance_color(n, (q[5] as Color).lerp(q[6], f))
		n += 1
		keep.append(q)
	_p = keep
	_mm.visible_instance_count = n
