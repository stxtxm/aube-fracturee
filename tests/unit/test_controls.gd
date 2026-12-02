extends "res://tests/lib/test_case.gd"
## Actions d'entrée : toutes déclarées, avec clavier et manette.


func test_actions_are_registered() -> void:
	for action in ["move_up", "move_down", "move_left", "move_right", "accept", "cancel", "menu"]:
		ok(InputMap.has_action(action), "action %s" % action)
		var has_key := false
		var has_pad := false
		for event in InputMap.action_get_events(action):
			has_key = has_key or event is InputEventKey
			has_pad = has_pad or event is InputEventJoypadButton or event is InputEventJoypadMotion
		ok(has_key and has_pad, "%s : clavier + manette" % action)


func test_injected_actions_drive_move_vector() -> void:
	var event := InputEventAction.new()
	event.action = "move_right"
	event.pressed = true
	event.strength = 0.8
	Input.parse_input_event(event)
	await frames(1)
	ok(Controls.move_vector().x > 0.5, "vecteur vers la droite")
	event = InputEventAction.new()
	event.action = "move_right"
	event.pressed = false
	Input.parse_input_event(event)
	await frames(1)
	near(Controls.move_vector().length(), 0.0, 0.01, "relâché")


func test_settings_persist_and_reject_bad_values() -> void:
	Settings.set_value("music_volume", 0.25)
	Settings.set_value("music_volume", "fort")
	Settings.load_settings()
	near(float(Settings.get_value("music_volume")), 0.25, 0.001, "valeur relue, valeur invalide ignorée")
