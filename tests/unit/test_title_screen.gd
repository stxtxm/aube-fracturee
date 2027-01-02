extends "res://tests/lib/test_case.gd"
## Écran titre : boutons proposés et fermeture sur bureau.

const GameRoot = preload("res://engine/game_root.gd")
const TitleScreen = preload("res://engine/ui/title_screen.gd")
const UI = preload("res://engine/ui/ui_theme.gd")
const SaveStore = preload("res://engine/core/save_store.gd")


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


func test_archived_save_is_explained() -> void:
	var archive := SaveStore.archive_path(Game.save_path, SaveStore.FORMAT_VERSION - 1)
	var file := FileAccess.open(archive, FileAccess.WRITE)
	file.store_string("{}")
	file.close()
	var title: TitleScreen = add(TitleScreen.new())
	title.show_title("")
	await frames(2)
	ok(title._buttons.get_child(0) is Label, "un mot explique où est passée l'ancienne partie")
	SaveStore.delete(archive)


func test_continue_shows_where_we_are() -> void:
	Game.map_id = "quai"
	Game.save_game()
	var title: TitleScreen = add(TitleScreen.new())
	title.show_title("")
	await frames(2)
	var fired := {"n": 0}
	title.continue_pressed.connect(func() -> void: fired["n"] += 1)
	(title._buttons.get_child(0) as Button).pressed.emit()
	eq(fired["n"], 1, "le premier bouton reprend la partie")
	ok(not title._buttons.is_visible_in_tree(), "un second appui pendant le fondu ne relance rien")
	eq(str(Game.save_summary()["place"]), str(Content.maps["quai"]["name"]), "avec le nom du quartier")


func test_panel_opened_at_startup_keeps_the_selection() -> void:
	DirAccess.make_dir_recursive_absolute("user://updates")
	var failure := FileAccess.open(UpdateBootstrap.FAILURE, FileAccess.WRITE)
	failure.store_string(JSON.stringify({"message": "Mise à jour annulée."}))
	failure.close()
	var game: GameRoot = GameRoot.new()
	game.fast = true
	add(game)
	game.show_title()
	await frames(4)
	ok(game.updates.update_panel.close_button.has_focus(), "Entrée ferme le panneau au lieu de lancer la partie derrière lui")
