extends CanvasLayer
## Commandes tactiles « à la console » : joystick flottant sur la moitié gauche
## (il apparaît sous le pouce et le suit), boutons A et B à droite, bouton menu.
## Elles injectent les mêmes actions que le clavier/la manette (move_*, accept,
## cancel, menu) : le reste du jeu ne fait aucune différence.
## Multi-touch : chaque doigt est suivi par son index (marcher + courir + A).

const UI = preload("res://engine/ui/ui_theme.gd")
const STICK_RADIUS := 74.0
const DEAD_ZONE := 0.2
const BUTTON_SLOP := 1.3

var active := true
var action_label := ""

var _pad: Control
var _stick_index := -1
var _stick_origin := Vector2.ZERO
var _stick_knob := Vector2.ZERO
var _stick_vector := Vector2.ZERO
var _sent := {"move_left": 0.0, "move_right": 0.0, "move_up": 0.0, "move_down": 0.0}
## index de doigt → nom de bouton ("a", "b", "menu")
var _fingers := {}
var _buttons := {}
var _flash := {}


func _ready() -> void:
	layer = 45
	process_mode = Node.PROCESS_MODE_ALWAYS
	_pad = Control.new()
	_pad.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_pad.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_pad.draw.connect(_draw_pad)
	add_child(_pad)
	_pad.resized.connect(_layout)
	_layout()
	visibility_changed.connect(func() -> void:
		if not visible:
			release_all()
	)


func set_active(value: bool) -> void:
	active = value
	if not value:
		release_all()
	_pad.queue_redraw()


func set_action_label(text: String) -> void:
	if text != action_label:
		action_label = text
		_pad.queue_redraw()


## Relâche tout (ouverture d'un menu, perte de focus…) : aucune touche ne reste bloquée.
func release_all() -> void:
	_stick_index = -1
	_stick_vector = Vector2.ZERO
	_send_stick()
	for index in _fingers.keys():
		_release_button(index)
	_fingers.clear()
	if _pad != null:
		_pad.queue_redraw()


func button_center(name: String) -> Vector2:
	return _buttons[name]["center"]


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_APPLICATION_PAUSED:
		release_all()


func _layout() -> void:
	var size := _pad.get_viewport_rect().size
	var inset := UI.safe_insets(size)
	var right := size.x - inset.z
	var bottom := size.y - inset.w
	_buttons = {
		"a": {"center": Vector2(right - 112, bottom - 146), "radius": 58.0, "action": "accept"},
		"b": {"center": Vector2(right - 236, bottom - 82), "radius": 42.0, "action": "cancel"},
		"menu": {"center": Vector2(right - 46, inset.y + 46), "radius": 30.0, "action": "menu"},
	}
	if _stick_index < 0:
		_stick_origin = _idle_origin()
		_stick_knob = _stick_origin
	_pad.queue_redraw()


func _idle_origin() -> Vector2:
	var size := _pad.get_viewport_rect().size
	var inset := UI.safe_insets(size)
	return Vector2(inset.x + 150, size.y - inset.w - 150)


func _input(event: InputEvent) -> void:
	if not visible or not active:
		return
	if event is InputEventScreenTouch:
		if event.pressed:
			if _press(event.index, event.position):
				get_viewport().set_input_as_handled()
		elif _fingers.has(event.index) or event.index == _stick_index:
			_release(event.index)
			get_viewport().set_input_as_handled()
	elif event is InputEventScreenDrag:
		if event.index == _stick_index:
			_drag_stick(event.position)
			get_viewport().set_input_as_handled()
		elif _fingers.has(event.index):
			_slide(event.index, event.position)
			get_viewport().set_input_as_handled()


func _press(index: int, pos: Vector2) -> bool:
	var hit := _button_at(pos)
	if not hit.is_empty():
		_fingers[index] = hit
		_press_button(hit)
		return true
	var size := _pad.get_viewport_rect().size
	if _stick_index < 0 and pos.x < size.x * 0.5 and pos.y > size.y * 0.22:
		_stick_index = index
		var margin := STICK_RADIUS + 12.0
		_stick_origin = Vector2(clampf(pos.x, margin, size.x * 0.5), clampf(pos.y, margin, size.y - margin))
		_drag_stick(pos)
		return true
	return false


func _release(index: int) -> void:
	if index == _stick_index:
		_stick_index = -1
		_stick_vector = Vector2.ZERO
		_stick_origin = _idle_origin()
		_stick_knob = _stick_origin
		_send_stick()
	if _fingers.has(index):
		_release_button(index)
		_fingers.erase(index)
	_pad.queue_redraw()


func _drag_stick(pos: Vector2) -> void:
	var delta := pos - _stick_origin
	if delta.length() > STICK_RADIUS:
		# La base suit le pouce : on ne « perd » jamais le joystick.
		_stick_origin = pos - delta.normalized() * STICK_RADIUS
		delta = pos - _stick_origin
	_stick_knob = pos
	var raw := delta / STICK_RADIUS
	var length := raw.length()
	_stick_vector = Vector2.ZERO if length < DEAD_ZONE else raw.normalized() * clampf((length - DEAD_ZONE) / (1.0 - DEAD_ZONE), 0.0, 1.0)
	_send_stick()
	_pad.queue_redraw()


func _send_stick() -> void:
	var wanted := {
		"move_right": maxf(_stick_vector.x, 0.0), "move_left": maxf(-_stick_vector.x, 0.0),
		"move_down": maxf(_stick_vector.y, 0.0), "move_up": maxf(-_stick_vector.y, 0.0),
	}
	for action in wanted:
		var strength: float = snappedf(wanted[action], 0.01)
		if strength != _sent[action]:
			_sent[action] = strength
			_emit(action, strength > 0.0, strength)


## Glisser d'un bouton à l'autre (A ↔ B) sans lever le doigt, comme sur console.
func _slide(index: int, pos: Vector2) -> void:
	var hit := _button_at(pos)
	if hit.is_empty() or hit == _fingers[index] or hit == "menu" or _fingers[index] == "menu":
		return
	_release_button(index)
	_fingers[index] = hit
	_press_button(hit)


func _button_at(pos: Vector2) -> String:
	var best := ""
	var best_distance := INF
	for name in _buttons:
		var data: Dictionary = _buttons[name]
		var distance: float = pos.distance_to(data["center"])
		if distance <= float(data["radius"]) * BUTTON_SLOP and distance < best_distance:
			best = name
			best_distance = distance
	return best


func _press_button(name: String) -> void:
	_flash[name] = 1.0
	Controls.vibrate("light")
	if name != "menu":
		_emit(str(_buttons[name]["action"]), true)
	_pad.queue_redraw()


func _release_button(index: int) -> void:
	var name := str(_fingers.get(index, ""))
	if name.is_empty():
		return
	if name == "menu":
		# Le menu s'ouvre au relâchement : un appui glissé n'ouvre rien par erreur.
		_emit("menu", true)
		_emit("menu", false)
	else:
		_emit(str(_buttons[name]["action"]), false)


func _emit(action: String, pressed: bool, strength: float = 1.0) -> void:
	var event := InputEventAction.new()
	event.action = action
	event.pressed = pressed
	event.strength = strength if pressed else 0.0
	Input.parse_input_event(event)


func is_held(name: String) -> bool:
	return _fingers.values().has(name)


func _process(delta: float) -> void:
	var redraw := false
	for name in _flash.keys():
		_flash[name] = maxf(float(_flash[name]) - delta * 4.0, 0.0)
		redraw = true
		if _flash[name] <= 0.0:
			_flash.erase(name)
	if redraw:
		_pad.queue_redraw()


func _draw_pad() -> void:
	if not active:
		return
	# Joystick : discret au repos, net sous le pouce.
	var using := _stick_index >= 0
	var alpha := 1.0 if using else 0.5
	_disc(_stick_origin, STICK_RADIUS, Color(UI.NIGHT, 0.34 * alpha), Color(1, 1, 1, 0.3 * alpha))
	if using and _stick_vector != Vector2.ZERO:
		var angle := _stick_vector.angle()
		_pad.draw_arc(_stick_origin, STICK_RADIUS, angle - 0.5, angle + 0.5, 16, UI.ACCENT, 5.0, true)
	var knob := _stick_origin + (_stick_knob - _stick_origin).limit_length(STICK_RADIUS) if using else _stick_origin
	_disc(knob, 32.0, Color(1, 1, 1, 0.8 * alpha), Color(1, 1, 1, 0.9 * alpha))
	for name in _buttons:
		var data: Dictionary = _buttons[name]
		var at: Vector2 = data["center"]
		var held := is_held(name)
		var radius: float = float(data["radius"]) * (0.92 if held else 1.0)
		# Le bouton d'action s'allume quand il y a quelque chose à faire.
		var lit: bool = name == "a" and not action_label.is_empty()
		_disc(at, radius, Color(UI.ACCENT, 0.95) if lit else Color(UI.NIGHT, 0.7 if held else 0.45), Color(1, 1, 1, 0.5 if held or lit else 0.28))
		var flash := float(_flash.get(name, 0.0))
		if flash > 0.0:
			_pad.draw_arc(at, radius + (1.0 - flash) * 22.0, 0.0, TAU, 48, Color(UI.ACCENT_LIGHT, flash * 0.8), 3.0, true)
		match name:
			"menu":
				for y: float in [-7.0, 0.0, 7.0]:
					_pad.draw_line(at + Vector2(-10, y), at + Vector2(10, y), Color.WHITE, 3.0, true)
			"b":
				_text(at, "Courir", 15, Color(1, 1, 1, 0.9), radius)
			"a":
				_text(at, action_label if lit else "A", 18 if lit else 30, UI.NIGHT if lit else Color(1, 1, 1, 0.85), radius)


func _disc(at: Vector2, radius: float, fill: Color, rim: Color) -> void:
	_pad.draw_circle(at, radius, fill, true, -1.0, true)
	_pad.draw_arc(at, radius, 0.0, TAU, 64, rim, 2.0, true)


## Libellé centré dans un bouton rond, réduit s'il déborde.
func _text(at: Vector2, text: String, size: int, color: Color, radius: float) -> void:
	var width := UI.FONT_BOLD.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	size = int(size * minf(1.0, (radius * 2.0 - 14.0) / width))
	width = UI.FONT_BOLD.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, size).x
	_pad.draw_string(UI.FONT_BOLD, at + Vector2(-width * 0.5, size * 0.36), text, HORIZONTAL_ALIGNMENT_LEFT, -1, size, color)
