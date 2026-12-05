extends "res://tests/lib/test_case.gd"
## HUD d'exploration : l'invite d'interaction (clavier/manette) doit rester
## lisible à l'horizontale au-dessus de la cible.

const Hud = preload("res://engine/ui/hud.gd")


func test_interaction_prompt_stays_horizontal() -> void:
	var hud: Hud = add(Hud.new())
	await frames(2)
	hud.set_prompt("Se réchauffer")
	await frames(2)
	var label := hud._prompt.get_child(0) as Label
	eq(label.autowrap_mode, TextServer.AUTOWRAP_OFF, "l'invite ne se coupe pas toute seule")
	ok(label.text.contains("Se réchauffer"), "le libellé de l'action est affiché")
	var minimum: Vector2 = hud._prompt.get_combined_minimum_size()
	ok(minimum.x > minimum.y, "le cartouche est plus large que haut (%s)" % minimum)


func test_prompt_hides_the_panel_when_empty() -> void:
	var hud: Hud = add(Hud.new())
	await frames(2)
	hud.set_prompt("Sauvegarder")
	await frames(2)
	hud.set_prompt("")
	await frames(2)
	eq(hud.prompt_text, "", "plus d'invite une fois hors portée")
	eq((hud._prompt.get_child(0) as Label).text, "", "le cartouche est vidé")
