extends "res://tests/lib/test_case.gd"
## Boîte de dialogue : lisible par-dessus un fondu, ▼ seulement quand elle attend le joueur,
## et aucun choix validé sans le bouton A.

const DialogueBox = preload("res://engine/ui/dialogue_box.gd")


func test_a_voice_in_the_dark_is_readable() -> void:
	var box: DialogueBox = add(DialogueBox.new())
	await frames(2)
	Screen.fade(1.0, 0.0)
	box.say("Allez, petit. Allez !")
	ok(box.layer > Screen.layer, "la réplique passe devant l'écran noir")
	Screen.fade(0.0, 0.0)
	await box.close()
	box.say("Ah ! Quand même.")
	ok(box.layer < Screen.layer, "puis reprend sa place")


func test_arrow_shows_only_while_waiting_for_the_player() -> void:
	var box: DialogueBox = add(DialogueBox.new())
	await frames(2)
	var state := {"done": false}
	var talk := func() -> void:
		await box.say("Bonjour.")
		state["done"] = true
	talk.call()
	ok(not box.next_icon.visible, "rien tant que le texte s'écrit")
	ok(await until(func() -> bool: return box.next_icon.visible, 3.0), "▼ une fois la réplique écrite")
	await press("accept")
	ok(await until(func() -> bool: return state["done"], 1.0), "un appui fait avancer")
	await frames(2)
	ok(box.is_open() and not box.next_icon.visible, "plus de ▼ pendant la suite de la scène")


func test_cancel_aims_at_the_last_choice_without_taking_it() -> void:
	var box: DialogueBox = add(DialogueBox.new())
	await frames(2)
	var state := {"picked": -1}
	var ask := func() -> void: state["picked"] = await box.choose(["Éteindre.", "Rallumer."])
	ask.call()
	await frames(3)
	await press("cancel")
	await press("cancel")
	eq(state["picked"], -1, "presser B pour accélérer ne choisit pas une fin")
	ok((box.choices.get_child(1) as Button).has_focus(), "B vise la dernière option")
	(box.choices.get_child(1) as Button).pressed.emit()
	eq(state["picked"], 1, "A la valide")
