extends Control

## Joystick virtuel 4 directions, adapté au tactile mobile et à la souris.
## Émet `direction_changed` à chaque changement de direction cardinale.

signal direction_changed(dir: Vector2i)

@export var base_radius: float = 88.0
@export var knob_radius: float = 34.0
@export var deadzone: float = 0.22
@export var max_offset: float = 58.0

var direction: Vector2i = Vector2i.ZERO

var _touch_index: int = -1
var _mouse_dragging: bool = false
var _knob_pos: Vector2 = Vector2.ZERO
var _return_tween: Tween

# Palette alignée sur UiTheme (parchemin/fantasy sombre)
const BASE_BG := Color(0.10, 0.11, 0.18, 0.42)
const BASE_RING := Color(1.0, 0.94, 0.78, 0.28)
const BASE_RING_ACTIVE := Color(0.94, 0.77, 0.36, 0.55)
const CROSS_COLOR := Color(1.0, 0.95, 0.82, 0.14)
const CROSS_ACTIVE := Color(1.0, 0.93, 0.72, 0.42)
const KNOB_BG := Color(0.16, 0.18, 0.28, 0.92)
const KNOB_BG_ACTIVE := Color(0.22, 0.24, 0.36, 0.96)
const KNOB_RING := Color(1.0, 0.95, 0.82, 0.55)
const KNOB_RING_ACTIVE := Color(0.96, 0.80, 0.40, 0.95)
const KNOB_GLOSS := Color(1.0, 1.0, 1.0, 0.10)


func _ready() -> void:
	var side := base_radius * 2.0
	custom_minimum_size = Vector2(side, side)
	mouse_filter = Control.MOUSE_FILTER_STOP
	set_process_unhandled_input(false)
	resized.connect(_on_resized)
	# _knob_pos sera centré quand la taille est connue.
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
	# En _input, event.position est en coordonnées viewport (pas local au Control).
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
	if local_pos.distance_to(_center()) > base_radius + 26.0:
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
	if local_pos.distance_to(_center()) > base_radius + 26.0:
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
	_return_tween.tween_method(_set_knob_pos, _knob_pos, _center(), 0.16)


func _set_knob_pos(pos: Vector2) -> void:
	_knob_pos = pos
	queue_redraw()


func _update_from_local(local_pos: Vector2) -> void:
	var center := _center()
	var delta := local_pos - center
	var length := delta.length()
	if length > max_offset:
		delta = delta.normalized() * max_offset
	elif length < 0.001:
		delta = Vector2.ZERO
	_knob_pos = center + delta
	_set_direction(_direction_from_offset(delta))
	queue_redraw()


func _direction_from_offset(offset: Vector2) -> Vector2i:
	var threshold := max_offset * deadzone
	if offset.length() < threshold:
		return Vector2i.ZERO
	# 4 directions cardinales : l'axe dominant gagne, avec hystérésis
	# pour éviter les bascules rapides près des diagonales.
	var ax := absf(offset.x)
	var ay := absf(offset.y)
	var bias := 1.35 if direction != Vector2i.ZERO else 1.0
	var horizontal := direction.x != 0
	var vertical := direction.y != 0
	if horizontal and not vertical:
		if ay > ax * bias:
			return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP
		return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
	if vertical and not horizontal:
		if ax > ay * bias:
			return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
		return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP
	if ax > ay:
		return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT
	return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP


func _set_direction(next: Vector2i) -> void:
	if next == direction:
		return
	direction = next
	direction_changed.emit(direction)


func _notification(what: int) -> void:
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

	# Base
	draw_circle(center, base_radius - 2.0, BASE_BG)
	draw_arc(center, base_radius - 2.0, 0.0, TAU, 64, BASE_RING_ACTIVE if active else BASE_RING, 2.5, true)
	draw_arc(center, base_radius * 0.58, 0.0, TAU, 48, Color(1, 1, 1, 0.06), 1.5, true)

	# Indicateurs directionnels
	_draw_direction_hint(center, Vector2.UP, Vector2i.UP, active)
	_draw_direction_hint(center, Vector2.DOWN, Vector2i.DOWN, active)
	_draw_direction_hint(center, Vector2.LEFT, Vector2i.LEFT, active)
	_draw_direction_hint(center, Vector2.RIGHT, Vector2i.RIGHT, active)

	# Knob
	var knob_col := KNOB_BG_ACTIVE if active else KNOB_BG
	var knob_ring := KNOB_RING_ACTIVE if active else KNOB_RING
	draw_circle(_knob_pos, knob_radius, knob_col)
	draw_arc(_knob_pos, knob_radius, 0.0, TAU, 48, knob_ring, 2.5, true)
	draw_circle(_knob_pos + Vector2(-knob_radius * 0.22, -knob_radius * 0.28), knob_radius * 0.38, KNOB_GLOSS)


func _draw_direction_hint(center: Vector2, dir_vec: Vector2, dir_id: Vector2i, active: bool) -> void:
	var tip := center + dir_vec * (base_radius - 16.0)
	var base := center + dir_vec * (base_radius - 34.0)
	var side := Vector2(-dir_vec.y, dir_vec.x) * 7.0
	var is_current := direction == dir_id
	var col := CROSS_ACTIVE if is_current else (CROSS_COLOR if not active else Color(1, 1, 1, 0.20))
	var points := PackedVector2Array([tip, base + side, base - side])
	draw_colored_polygon(points, col)
