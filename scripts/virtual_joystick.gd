extends Control

## Joystick virtuel 4 directions haute précision, adapté au tactile mobile et à la souris.
## Émet `direction_changed` à chaque changement de direction cardinale.

signal direction_changed(dir: Vector2i)

@export var base_radius: float = 88.0
@export var knob_radius: float = 34.0
@export var deadzone: float = 0.19
@export var max_offset: float = 60.0

var direction: Vector2i = Vector2i.ZERO
var secondary_direction: Vector2i = Vector2i.ZERO
var strength: float = 0.0
var analog_vector: Vector2 = Vector2.ZERO

var _touch_index: int = -1
var _mouse_dragging: bool = false
var _knob_pos: Vector2 = Vector2.ZERO
var _return_tween: Tween

const BASE_BG := Color(0.08, 0.09, 0.16, 0.48)
const BASE_INNER := Color(0.14, 0.16, 0.25, 0.35)
const BASE_RING := Color(1.0, 0.94, 0.78, 0.32)
const BASE_RING_ACTIVE := Color(0.95, 0.78, 0.36, 0.72)
const SECTOR_GLOW := Color(0.96, 0.80, 0.38, 0.20)
const CROSS_COLOR := Color(1.0, 0.95, 0.82, 0.16)
const CROSS_ACTIVE := Color(1.0, 0.90, 0.56, 0.82)
const KNOB_SHADOW := Color(0.02, 0.02, 0.05, 0.40)
const KNOB_BG := Color(0.16, 0.19, 0.29, 0.94)
const KNOB_BG_ACTIVE := Color(0.24, 0.27, 0.40, 0.98)
const KNOB_RING := Color(1.0, 0.95, 0.82, 0.58)
const KNOB_RING_ACTIVE := Color(0.98, 0.82, 0.42, 0.98)
const KNOB_GLOSS := Color(1.0, 1.0, 1.0, 0.14)


func _ready() -> void:
	var side := base_radius * 2.0
	custom_minimum_size = Vector2(side, side)
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_process_unhandled_input(false)
	resized.connect(_on_resized)
	call_deferred("_sync_knob_to_center")


func _on_resized() -> void:
	if not _is_active():
		_knob_pos = _center()
		queue_redraw()


func _sync_knob_to_center() -> void:
	if not _is_active():
		_knob_pos = _center()
		queue_redraw()


func _center() -> Vector2:
	return size * 0.5


func _is_active() -> bool:
	return _touch_index != -1 or _mouse_dragging


func _gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		if event.pressed:
			if _begin_touch(event.index, event.position):
				accept_event()
		elif event.index == _touch_index:
			_end_touch(event.index)
			accept_event()
		return

	if event is InputEventScreenDrag and event.index == _touch_index:
		_move_touch(event.index, event.position)
		accept_event()
		return

	if event is InputEventMouseButton:
		if event.button_index != MOUSE_BUTTON_LEFT:
			return
		if event.pressed:
			if _begin_mouse(event.position):
				accept_event()
		elif _mouse_dragging:
			_end_mouse()
			accept_event()
		return

	if event is InputEventMouseMotion and _mouse_dragging:
		_move_mouse(event.position)
		accept_event()


func _input(event: InputEvent) -> void:
	# Capture les drags/releases hors du Control tant que le joystick est actif.
	if _touch_index != -1:
		if event is InputEventScreenDrag and event.index == _touch_index:
			_move_touch(event.index, get_global_transform_with_canvas().affine_inverse() * event.position)
			accept_event()
		elif event is InputEventScreenTouch and event.index == _touch_index and not event.pressed:
			_end_touch(event.index)
			accept_event()
	elif _mouse_dragging:
		if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed:
			_end_mouse()
			accept_event()
		elif event is InputEventMouseMotion:
			_move_mouse(get_global_transform_with_canvas().affine_inverse() * event.position)
			accept_event()


func _begin_touch(index: int, local_pos: Vector2) -> bool:
	if _touch_index != -1:
		return false
	if local_pos.distance_to(_center()) > base_radius + 32.0:
		return false
	_touch_index = index
	_kill_return_tween()
	_update_from_local(local_pos)
	queue_redraw()
	return true


func _move_touch(index: int, local_pos: Vector2) -> void:
	if index != _touch_index:
		return
	_update_from_local(local_pos)


func _end_touch(index: int) -> void:
	if index != _touch_index:
		return
	_touch_index = -1
	_release()


func _begin_mouse(local_pos: Vector2) -> bool:
	if local_pos.distance_to(_center()) > base_radius + 32.0:
		return false
	_mouse_dragging = true
	_kill_return_tween()
	_update_from_local(local_pos)
	queue_redraw()
	return true


func _move_mouse(local_pos: Vector2) -> void:
	if not _mouse_dragging:
		return
	_update_from_local(local_pos)


func _end_mouse() -> void:
	if not _mouse_dragging:
		return
	_mouse_dragging = false
	_release()


func _release() -> void:
	strength = 0.0
	analog_vector = Vector2.ZERO
	secondary_direction = Vector2i.ZERO
	_set_direction(Vector2i.ZERO)
	_animate_knob_to_center()
	queue_redraw()


func _kill_return_tween() -> void:
	if _return_tween != null and _return_tween.is_valid():
		_return_tween.kill()
	_return_tween = null


func _animate_knob_to_center() -> void:
	_kill_return_tween()
	_return_tween = create_tween()
	_return_tween.set_ease(Tween.EASE_OUT)
	_return_tween.set_trans(Tween.TRANS_BACK)
	_return_tween.tween_method(_set_knob_pos, _knob_pos, _center(), 0.14)


func _set_knob_pos(pos: Vector2) -> void:
	_knob_pos = pos
	queue_redraw()


func _update_from_local(local_pos: Vector2) -> void:
	var center := _center()
	var delta := local_pos - center
	var length := delta.length()
	if length > max_offset:
		delta = delta.normalized() * max_offset
		length = max_offset
	elif length < 0.001:
		delta = Vector2.ZERO
		length = 0.0
	_knob_pos = center + delta

	var threshold := max_offset * deadzone
	if length < threshold:
		strength = 0.0
		analog_vector = Vector2.ZERO
		secondary_direction = Vector2i.ZERO
		_set_direction(Vector2i.ZERO)
	else:
		strength = clampf((length - threshold) / maxf(1.0, max_offset - threshold), 0.0, 1.0)
		analog_vector = delta / max_offset
		var next := _direction_from_offset(delta)
		secondary_direction = _secondary_from_offset(delta, next)
		_set_direction(next)
	queue_redraw()


func _direction_from_offset(offset: Vector2) -> Vector2i:
	var ax := absf(offset.x)
	var ay := absf(offset.y)
	var min_switch := max_offset * 0.24
	# Hystérésis angulaire (~51°): évite les zig-zags près des diagonales tout en gardant des virages nets.
	var bias := 1.24 if direction != Vector2i.ZERO else 1.0
	var horizontal := direction.x != 0
	var vertical := direction.y != 0
	if horizontal and not vertical:
		if ay > ax * bias and ay >= min_switch:
			return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP
		return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
	if vertical and not horizontal:
		if ax > ay * bias and ax >= min_switch:
			return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
		return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP
	if ax >= ay:
		return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
	return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP


func _secondary_from_offset(offset: Vector2, primary: Vector2i) -> Vector2i:
	var assist_threshold := max_offset * 0.30
	if primary.x != 0:
		if absf(offset.y) >= assist_threshold:
			return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP
	elif primary.y != 0:
		if absf(offset.x) >= assist_threshold:
			return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
	return Vector2i.ZERO


func _set_direction(next: Vector2i) -> void:
	if next == direction:
		return
	direction = next
	direction_changed.emit(direction)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_WM_WINDOW_FOCUS_OUT:
		if _is_active():
			_touch_index = -1
			_mouse_dragging = false
			_release()
		return
	if what == NOTIFICATION_VISIBILITY_CHANGED and not is_visible_in_tree():
		if _is_active():
			_touch_index = -1
			_mouse_dragging = false
			_release()


func _draw() -> void:
	var center := _center()
	if _knob_pos == Vector2.ZERO and center.x > 0.0:
		_knob_pos = center
	var active := _is_active()

	# Ombre douce de la base
	draw_circle(center + Vector2(0, 3), base_radius, Color(0, 0, 0, 0.22))
	# Disque principal et anneau intérieur
	draw_circle(center, base_radius - 2.0, BASE_BG)
	draw_circle(center, max_offset * deadzone, BASE_INNER)
	draw_arc(center, base_radius - 2.0, 0.0, TAU, 64, BASE_RING_ACTIVE if active else BASE_RING, 2.5, true)
	draw_arc(center, base_radius * 0.58, 0.0, TAU, 48, Color(1, 1, 1, 0.07), 1.5, true)

	# Secteur lumineux dans la direction active
	if direction != Vector2i.ZERO:
		var ang := Vector2(direction).angle()
		draw_arc(center, base_radius - 7.0, ang - PI * 0.22, ang + PI * 0.22, 24, SECTOR_GLOW, 12.0, true)

	# Repères diagonaux discrets (lisibilité de la zone d'axe)
	for i in 4:
		var diag_ang := PI * 0.25 + float(i) * PI * 0.5
		var dv := Vector2(cos(diag_ang), sin(diag_ang))
		draw_line(center + dv * (base_radius * 0.34), center + dv * (base_radius - 10.0), Color(1, 1, 1, 0.06), 1.2)

	# Indicateurs directionnels
	_draw_direction_hint(center, Vector2.UP, Vector2i.UP, active)
	_draw_direction_hint(center, Vector2.DOWN, Vector2i.DOWN, active)
	_draw_direction_hint(center, Vector2.LEFT, Vector2i.LEFT, active)
	_draw_direction_hint(center, Vector2.RIGHT, Vector2i.RIGHT, active)

	# Ombre et bouton du stick
	draw_circle(_knob_pos + Vector2(0, 3), knob_radius, KNOB_SHADOW)
	var knob_col := KNOB_BG_ACTIVE if active else KNOB_BG
	var knob_ring := KNOB_RING_ACTIVE if active else KNOB_RING
	draw_circle(_knob_pos, knob_radius, knob_col)
	draw_arc(_knob_pos, knob_radius, 0.0, TAU, 48, knob_ring, 2.5, true)
	draw_arc(_knob_pos, knob_radius - 5.0, 0.0, TAU, 36, Color(1, 1, 1, 0.07), 1.2, true)
	draw_circle(_knob_pos + Vector2(-knob_radius * 0.22, -knob_radius * 0.28), knob_radius * 0.36, KNOB_GLOSS)


func _draw_direction_hint(center: Vector2, dir_vec: Vector2, dir_id: Vector2i, active: bool) -> void:
	var is_current := direction == dir_id
	var push := 2.5 * strength if is_current else 0.0
	var tip := center + dir_vec * (base_radius - 14.0 + push)
	var base := center + dir_vec * (base_radius - 31.0 + push * 0.5)
	var side := Vector2(-dir_vec.y, dir_vec.x) * (8.0 if is_current else 6.5)
	var col := CROSS_ACTIVE if is_current else (CROSS_COLOR if not active else Color(1, 1, 1, 0.22))
	var points := PackedVector2Array([tip, base + side, base - side])
	draw_colored_polygon(points, col)
