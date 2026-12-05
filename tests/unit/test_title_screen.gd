extends "res://tests/lib/test_case.gd"
## Écran titre : boutons proposés et fermeture sur bureau.

const TitleScreen = preload("res://engine/ui/title_screen.gd")
const UI = preload("res://engine/ui/ui_theme.gd")


func test_title_offers_quit_on_desktop() -> void:
	var title: TitleScreen = add(TitleScreen.new())
	await frames(2)
	title.show_title("v0.0.0 · b1")
	await frames(3)
	var quit := find_button(title, "Quitter")
	ok(quit != null, "l'écran titre propose de quitter sur bureau")
	ok(find_button(title, "Nouvelle partie") != null, "les boutons habituels sont là")
	var fired := {"n": 0}
	title.quit_pressed.connect(func() -> void: fired["n"] += 1)
	quit.pressed.emit()
	eq(fired["n"], 1, "un seul appui suffit depuis l'écran titre")


func test_quit_rule_follows_the_platform() -> void:
	ok(UI.shows_quit_button(false), "bouton Quitter demandé sur bureau")
	ok(not UI.shows_quit_button(true), "jamais demandé sur mobile")
