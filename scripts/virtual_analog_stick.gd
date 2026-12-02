extends Control

signal vector_changed(value: Vector2)

const STICK_RADIUS := 88.0
const KNOB_RADIUS := 31.0
const MAX_TRAVEL := 48.0
const DEAD_ZONE := 0.2

var value := Vector2.ZERO
var _touch_index := -1
var _mouse_active := false


func _ready() -> void:
	custom_minimum_size = Vector2.ONE * (STICK_RADIUS * 2.0)
	mouse_filter = Control.MOUSE_FILTER_STOP
	queue_redraw()


func _draw() -> void:
	var center := size * 0.5
	draw_circle(center, STICK_RADIUS, Color(0.035, 0.055, 0.105, 0.76))
	draw_arc(center, STICK_RADIUS - 1.0, 0.0, TAU, 64, Color(0.97, 0.83, 0.52, 0.86), 3.0, true)
	draw_arc(center, MAX_TRAVEL, 0.0, TAU, 48, Color(0.72, 0.78, 0.91, 0.18), 1.0, true)
	draw_circle(center + value * MAX_TRAVEL, KNOB_RADIUS, Color(0.96, 0.79, 0.37, 0.96))
	draw_arc(center + value * MAX_TRAVEL, KNOB_RADIUS, 0.0, TAU, 48, Color(1.0, 0.96, 0.84, 0.95), 2.0, true)


func _gui_input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if touch.pressed and _touch_index == -1:
			_touch_index = touch.index
			_update_value(_local_position(touch.position))
			accept_event()
		elif not touch.pressed and touch.index == _touch_index:
			_touch_index = -1
			_set_value(Vector2.ZERO)
			accept_event()
	elif event is InputEventScreenDrag:
		var drag := event as InputEventScreenDrag
		if drag.index == _touch_index:
			_update_value(_local_position(drag.position))
			accept_event()
	elif event is InputEventMouseButton:
		var mouse := event as InputEventMouseButton
		if mouse.button_index == MOUSE_BUTTON_LEFT:
			_mouse_active = mouse.pressed
			_update_value(_local_position(mouse.position) if mouse.pressed else size * 0.5)
			accept_event()
	elif event is InputEventMouseMotion and _mouse_active:
		var motion := event as InputEventMouseMotion
		_update_value(_local_position(motion.position))
		accept_event()


func _local_position(screen_position: Vector2) -> Vector2:
	return get_global_transform_with_canvas().affine_inverse() * screen_position


func _update_value(position: Vector2) -> void:
	var offset := position - size * 0.5
	_set_value((offset / MAX_TRAVEL).limit_length(1.0))


func _set_value(next_value: Vector2) -> void:
	if next_value.length() < DEAD_ZONE:
		next_value = Vector2.ZERO
	if value.is_equal_approx(next_value):
		return
	value = next_value
	queue_redraw()
	vector_changed.emit(value)


func cancel_input() -> void:
	_touch_index = -1
	_mouse_active = false
	_set_value(Vector2.ZERO)
