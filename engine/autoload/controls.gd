extends Node
## Autoload « Controls » : actions d'entrée du jeu (clavier, manette, tactile),
## périphérique actif et retours haptiques.
##
## Le jeu ne lit JAMAIS de touche directement : uniquement ces actions.
##   move_up/down/left/right  déplacement (analogique avec la manette/joystick)
##   accept                   A : parler, valider, frappe synchronisée
##   cancel                   B : retour ; maintenu sur la carte = courir
##   menu                     ouvrir/fermer le menu
## Les commandes tactiles (engine/ui/touch_controls.gd) injectent ces mêmes actions.

signal device_changed(device: String)

const KEYBOARD := "keyboard"
const GAMEPAD := "gamepad"
const TOUCH := "touch"

var device := KEYBOARD


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	register_actions()
	if is_mobile():
		device = TOUCH


static func is_mobile() -> bool:
	return OS.has_feature("mobile") or OS.has_feature("android") or OS.has_feature("ios") or OS.has_feature("web_android") or OS.has_feature("web_ios")


static func bindings() -> Dictionary:
	return {
		"move_up": [_key(KEY_UP), _phys(KEY_W), _joy(JOY_BUTTON_DPAD_UP), _axis(JOY_AXIS_LEFT_Y, -1.0)],
		"move_down": [_key(KEY_DOWN), _phys(KEY_S), _joy(JOY_BUTTON_DPAD_DOWN), _axis(JOY_AXIS_LEFT_Y, 1.0)],
		"move_left": [_key(KEY_LEFT), _phys(KEY_A), _joy(JOY_BUTTON_DPAD_LEFT), _axis(JOY_AXIS_LEFT_X, -1.0)],
		"move_right": [_key(KEY_RIGHT), _phys(KEY_D), _joy(JOY_BUTTON_DPAD_RIGHT), _axis(JOY_AXIS_LEFT_X, 1.0)],
		"accept": [_key(KEY_ENTER), _key(KEY_KP_ENTER), _key(KEY_SPACE), _phys(KEY_E), _joy(JOY_BUTTON_A)],
		"cancel": [_key(KEY_BACKSPACE), _phys(KEY_X), _key(KEY_SHIFT), _joy(JOY_BUTTON_B)],
		"menu": [_key(KEY_ESCAPE), _key(KEY_TAB), _key(KEY_M), _joy(JOY_BUTTON_START), _joy(JOY_BUTTON_Y)],
	}


## Déclare les actions du jeu et complète les actions ui_* de Godot (navigation
## des menus au clavier ZQSD/WASD et à la manette).
static func register_actions() -> void:
	var all := bindings()
	for action in all:
		if InputMap.has_action(action):
			InputMap.erase_action(action)
		InputMap.add_action(action, 0.4)
		for event in all[action]:
			InputMap.action_add_event(action, event)
	var ui_extra := {
		"ui_up": [_phys(KEY_W)], "ui_down": [_phys(KEY_S)], "ui_left": [_phys(KEY_A)], "ui_right": [_phys(KEY_D)],
		"ui_accept": [_phys(KEY_E), _joy(JOY_BUTTON_A)], "ui_cancel": [_key(KEY_BACKSPACE), _phys(KEY_X), _joy(JOY_BUTTON_B)],
	}
	for action in ui_extra:
		for event in ui_extra[action]:
			if not InputMap.action_has_event(action, event):
				InputMap.action_add_event(action, event)


## Vecteur de déplacement analogique (-1..1) toutes sources confondues.
func move_vector() -> Vector2:
	return Input.get_vector("move_left", "move_right", "move_up", "move_down")


func touch_controls_wanted() -> bool:
	match str(Settings.get_value("touch_controls")):
		"on":
			return true
		"off":
			return false
	return device == TOUCH


## Libellé court d'une action pour les invites (« E », « A »…).
func glyph(action: String) -> String:
	if device == KEYBOARD:
		return {"accept": "E", "cancel": "X", "menu": "Échap"}.get(action, action)
	return {"accept": "A", "cancel": "B", "menu": "☰"}.get(action, action)


## Retour haptique : "light" (boutons), "medium" (coups), "heavy" (critiques, boss).
func vibrate(strength: String = "light") -> void:
	if not is_mobile() or not bool(Settings.get_value("vibration")):
		return
	match strength:
		"heavy":
			Input.vibrate_handheld(45, 1.0)
		"medium":
			Input.vibrate_handheld(24, 0.6)
		_:
			Input.vibrate_handheld(10, 0.35)


func _input(event: InputEvent) -> void:
	var detected := ""
	if event is InputEventScreenTouch or event is InputEventScreenDrag:
		detected = TOUCH
	elif event is InputEventKey and event.pressed:
		detected = KEYBOARD
	elif event is InputEventMouseButton and event.pressed and event.device != InputEvent.DEVICE_ID_EMULATION:
		detected = KEYBOARD
	elif event is InputEventJoypadButton and event.pressed:
		detected = GAMEPAD
	elif event is InputEventJoypadMotion and absf(event.axis_value) > 0.5:
		detected = GAMEPAD
	if not detected.is_empty() and detected != device:
		device = detected
		device_changed.emit(device)


static func _key(code: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.keycode = code
	return event


## Touche par position physique : WASD devient ZQSD sur un clavier AZERTY.
static func _phys(code: Key) -> InputEventKey:
	var event := InputEventKey.new()
	event.physical_keycode = code
	return event


static func _joy(button: JoyButton) -> InputEventJoypadButton:
	var event := InputEventJoypadButton.new()
	event.button_index = button
	return event


static func _axis(axis: JoyAxis, value: float) -> InputEventJoypadMotion:
	var event := InputEventJoypadMotion.new()
	event.axis = axis
	event.axis_value = value
	return event
