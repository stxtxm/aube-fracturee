extends Control

## Joystick virtuel 4 directions, adapté au tactile mobile et à la souris.
## Émet `direction_changed` à chaque changement de direction cardinale.

signal direction_changed(dir: Vector2i)

@export var base_radius: float = 96.0
@export var knob_radius: float = 38.0
@export var deadzone: float = 0.20
@export var max_offset: float = 64.0

var direction: Vector2i = Vector2i.ZERO
var secondary_direction: Vector2i = Vector2i.ZERO
var strength: float = 0.0
var analog_vector: Vector2 = Vector2.ZERO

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


func _secondary_from_offset(offset: Vector2, primary: Vector2i) -> Vector2i:
	if primary == Vector2i.ZERO:
		return Vector2i.ZERO
	var ax := absf(offset.x)
	var ay := absf(offset.y)
	# Axe secondaire proposé seulement si le joystick est suffisamment incliné et
	# proche d'une diagonale : permet l'assistance de virage d'overworld.gd.
	var min_ratio := 0.55
	if primary.x != 0:
		if ay < ax * min_ratio:
			return Vector2i.ZERO
		return Vector2i.DOWN if offset.y > 0.0 else Vector2i.UP
	if ax < ay * min_ratio:
		return Vector2i.ZERO
	return Vector2i.RIGHT if offset.x > 0.0 else Vector2i.LEFT


func _direction_from_offset(offset: Vector2) -> Vector2i:
	var threshold := max_offset * deadzone
	if offset.length() < threshold:
		return Vector2i.ZERO

	# Détection par secteur angulaire avec hystérésis forte.
	# 4 secteurs de 90° centrés sur les axes cardinaux.
	# Pour changer de direction, il faut dépasser la frontière du secteur
	# courant de HYSTERESIS_DEG degrés, ce qui évite les bascules près des diagonales.
	const HYSTERESIS_DEG := 28.0
	var angle := rad_to_deg(offset.angle()) # -180..180, 0 = droite
	# Normaliser en 0..360
	if angle < 0.0:
		angle += 360.0

	var candidates := [
		{"dir": Vector2i.RIGHT, "center": 0.0},
		{"dir": Vector2i.DOWN, "center": 90.0},
		{"dir": Vector2i.LEFT, "center": 180.0},
		{"dir": Vector2i.UP, "center": 270.0},
	]

	# Si une direction est déjà active, la garder tant qu'on reste dans
	# son secteur élargi (90° + 2*hysteresis).
	if direction != Vector2i.ZERO:
		var current_center := 0.0
		for c in candidates:
			if c["dir"] == direction:
				current_center = float(c["center"])
				break
		var diff := _angle_diff_deg(angle, current_center)
		if absf(diff) <= 45.0 + HYSTERESIS_DEG:
			return direction

	# Pas de direction active ou sortie du secteur élargi : choisir le secteur le plus proche.
	var best_dir := Vector2i.RIGHT
	var best_dist := 999.0
	for c in candidates:
		var d: float = absf(_angle_diff_deg(angle, float(c["center"])))
		if d < best_dist:
			best_dist = d
			best_dir = c["dir"]
	return best_dir


func _angle_diff_deg(a: float, b: float) -> float:
	# Différence signée a-b dans [-180, 180]
	var d := fmod(a - b + 540.0, 360.0) - 180.0
	return d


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

	# Secteur actif : surbrillance visuelle pour confirmer la direction détectée.
	if direction != Vector2i.ZERO:
		_draw_active_sector(center, direction)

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


func _draw_active_sector(center: Vector2, dir: Vector2i) -> void:
	var center_angle := Vector2(dir.x, dir.y).angle()
	var half_span := deg_to_rad(42.0)
	var inner_r := base_radius * 0.30
	var outer_r := base_radius - 6.0
	var steps := 16
	var points := PackedVector2Array()
	var colors := PackedColorArray()
	for i in range(steps + 1):
		var t := float(i) / float(steps)
		var a := center_angle - half_span + t * half_span * 2.0
		points.append(center + Vector2(cos(a), sin(a)) * outer_r)
		colors.append(Color(0.96, 0.80, 0.40, 0.12))
	for i in range(steps, -1, -1):
		var t := float(i) / float(steps)
		var a := center_angle - half_span + t * half_span * 2.0
		points.append(center + Vector2(cos(a), sin(a)) * inner_r)
		colors.append(Color(0.96, 0.80, 0.40, 0.03))
	draw_polygon(points, colors)


func _draw_direction_hint(center: Vector2, dir_vec: Vector2, dir_id: Vector2i, active: bool) -> void:
	var is_current := direction == dir_id
	var tip_r := base_radius - 14.0
	var base_r := base_radius - 36.0
	var half_w := 9.0 if is_current else 7.0
	var tip := center + dir_vec * tip_r
	var base_pt := center + dir_vec * base_r
	var side := Vector2(-dir_vec.y, dir_vec.x) * half_w
	var col := CROSS_ACTIVE if is_current else (CROSS_COLOR if not active else Color(1, 1, 1, 0.22))
	var points := PackedVector2Array([tip, base_pt + side, base_pt - side])
	draw_colored_polygon(points, col)
	if is_current:
		# Petit contour lumineux pour renforcer la lisibilité.
		draw_polyline(PackedVector2Array([base_pt + side, tip, base_pt - side, base_pt + side]), Color(1.0, 0.95, 0.75, 0.35), 1.5, true)
