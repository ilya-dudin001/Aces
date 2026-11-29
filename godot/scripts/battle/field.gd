class_name BattleField
extends RefCounted
## Поле боя ↔ 3D.
##
## Логика боя двумерная и та же, что в игре: поле 288×360 (FIELD_W × H), y вниз.
## На экране поле — центральный прямоугольник кадра 1110×940 (по бокам — панели).
## Точка поля переносится в 3D вдоль луча камеры на заданную высоту: самолёты и
## снаряды — на плоскость полёта, а наземные цели обратно проецируются на поле.
## Поэтому попадание засчитывается там, где игрок видит цель.

const W := 288.0
const H := 360.0
const VIEW := Vector2(1110.0, 940.0)
const RECT_W := VIEW.y * W / H                 # ширина поля на экране (752)
const RECT_X := (VIEW.x - RECT_W) / 2.0        # левый край поля на экране (179)

var cam: Camera3D
var _tv := 0.0
var _th := 0.0
var _xf := Transform3D.IDENTITY
var _inv := Transform3D.IDENTITY


func _init(camera: Camera3D, fov_deg: float) -> void:
	cam = camera
	_tv = tan(deg_to_rad(fov_deg) / 2.0)
	_th = _tv * VIEW.x / VIEW.y


## Вызывать раз в кадр после сдвига камеры.
func begin_frame() -> void:
	_xf = cam.global_transform
	_inv = _xf.affine_inverse()


## Точка поля (x, y) → 3D на высоте h.
func to_world(x: float, y: float, h: float) -> Vector3:
	var u := (RECT_X + x / W * RECT_W) / VIEW.x * 2.0 - 1.0
	var v := 1.0 - y / H * 2.0
	var dir := _xf.basis * Vector3(u * _th, v * _tv, -1.0)
	var dist := (h - _xf.origin.y) / dir.y
	return _xf.origin + dir * dist


## 3D-точка → координаты поля (там, где её видно на экране).
func to_field(p: Vector3) -> Vector2:
	var l := _inv * p
	var d: float = max(0.001, -l.z)
	var u := l.x / d / _th
	var v := l.y / d / _tv
	return Vector2(((u + 1.0) * 0.5 * VIEW.x - RECT_X) / RECT_W * W, (1.0 - v) * 0.5 * H)


## Точка поля → координаты интерфейса (кадр 1110×940).
func to_screen(x: float, y: float) -> Vector2:
	return Vector2(RECT_X + x / W * RECT_W, y / H * VIEW.y)


## Сколько мировых единиц в одной единице поля на высоте h в строке y.
## Модели самолётов строились «1 ед. = 1 px спрайта», поэтому масштаб k(y)
## даёт на экране тот же размер, что у спрайта в 2D-игре, независимо от перспективы.
func k(y: float, h: float) -> float:
	return (to_world(W, y, h).x - to_world(0.0, y, h).x) / W


## Сколько пикселей интерфейса в одной единице поля.
func px_per_unit() -> float:
	return RECT_W / W
