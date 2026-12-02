extends "res://tests/lib/test_case.gd"
## Commandes tactiles : joystick flottant, A/B, menu, multi-touch, glissé.
## Les touchers passent par Viewport.push_input (coordonnées locales) : en
## headless, la fenêtre fait 0×0 et Input ne transmet rien aux nœuds.

const TouchControls = preload("res://engine/ui/touch_controls.gd")

var pad: TouchControls


func before_each() -> void:
	pad = add(TouchControls.new())
	pad.visible = true
	pad.set_active(true)
	await frames(2)


func after_each() -> void:
	pad.release_all()


func _touch(index: int, pos: Vector2, pressed: bool) -> void:
	var event := InputEventScreenTouch.new()
	event.index = index
	event.position = pos
	event.pressed = pressed
	tree.root.push_input(event, true)


func _drag(index: int, pos: Vector2) -> void:
	var event := InputEventScreenDrag.new()
	event.index = index
	event.position = pos
	tree.root.push_input(event, true)


func test_floating_joystick_moves() -> void:
	var origin := Vector2(300, 500)
	_touch(0, origin, true)
	await frames(1)
	near(Controls.move_vector().length(), 0.0, 0.01, "rien dans la zone morte")
	_drag(0, origin + Vector2(70, 0))
	await frames(1)
	ok(Controls.move_vector().x > 0.7, "joystick vers la droite : %s" % Controls.move_vector())
	_drag(0, origin + Vector2(0, -400))
	await frames(1)
	ok(Controls.move_vector().y < -0.9, "la base suit le pouce, toujours pleine puissance vers le haut")
	_touch(0, origin, false)
	await frames(1)
	near(Controls.move_vector().length(), 0.0, 0.01, "relâché = arrêt")


func test_buttons_press_and_release() -> void:
	_touch(1, pad.button_center("a"), true)
	await frames(1)
	ok(Input.is_action_pressed("accept"), "A maintenu")
	_touch(1, pad.button_center("a"), false)
	await frames(1)
	ok(not Input.is_action_pressed("accept"), "A relâché")


func test_multitouch_walk_and_run() -> void:
	_touch(0, Vector2(300, 500), true)
	_drag(0, Vector2(380, 500))
	_touch(1, pad.button_center("b"), true)
	await frames(1)
	ok(Controls.move_vector().x > 0.7, "on marche…")
	ok(Input.is_action_pressed("cancel"), "…et on court en même temps")
	_touch(1, pad.button_center("b"), false)
	await frames(1)
	ok(Controls.move_vector().x > 0.7, "relâcher B ne coupe pas le joystick")


func test_slide_between_buttons() -> void:
	_touch(2, pad.button_center("b"), true)
	await frames(1)
	_drag(2, pad.button_center("a"))
	await frames(1)
	ok(Input.is_action_pressed("accept"), "glisser de B vers A appuie sur A")
	ok(not Input.is_action_pressed("cancel"), "et relâche B")


func test_menu_button_fires_on_release() -> void:
	_touch(3, pad.button_center("menu"), true)
	await frames(1)
	ok(not Input.is_action_just_pressed("menu"), "pas d'ouverture à l'appui")
	_touch(3, pad.button_center("menu"), false)
	await frames(1)
	ok(Input.is_action_just_pressed("menu"), "ouverture au relâchement")


func test_deactivation_releases_everything() -> void:
	_touch(1, pad.button_center("b"), true)
	_touch(0, Vector2(300, 500), true)
	_drag(0, Vector2(380, 500))
	await frames(1)
	pad.set_active(false)
	await frames(1)
	ok(not Input.is_action_pressed("cancel"), "B relâché")
	near(Controls.move_vector().length(), 0.0, 0.01, "joystick relâché")
	_touch(4, pad.button_center("a"), true)
	await frames(1)
	ok(not Input.is_action_pressed("accept"), "inactif : les touches sont ignorées")
	_touch(4, pad.button_center("a"), false)

