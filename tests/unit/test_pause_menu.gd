extends "res://tests/lib/test_case.gd"
## Menu de pause : mise en page portrait, défilement tactile et fermeture sur bureau.

const PauseMenu = preload("res://engine/ui/pause_menu.gd")


func after_each() -> void:
	tree.root.size = Vector2i(1280, 720)


func test_drag_scroll_math() -> void:
	eq(PauseMenu.drag_scroll(100, 500.0, 460.0), 140, "glisser vers le haut fait défiler")
	eq(PauseMenu.drag_scroll(10, 500.0, 560.0), 0, "glisser vers le bas est borné à zéro")
	eq(PauseMenu.drag_scroll(0, 0.0, -37.6), 38, "glissement arrondi")


func test_portrait_options_panel_and_touch_scroll() -> void:
	tree.root.size = Vector2i(1080, 2424)
	await frames(2)
	var menu: PauseMenu = add(PauseMenu.new())
	menu.open(true)
	await frames(2)
	ok(menu._compact, "portrait traité comme compact")
	ok(menu._panel.size.y > 620.0, "panneau plus haut en portrait")
	ok(menu._scroll.follow_focus, "le focus fait défiler le contenu")
	# Contenu artificiellement long pour vérifier le glissement tactile.
	menu._content.custom_minimum_size.y = 5000.0
	await frames(2)
	var before := menu._scroll.scroll_vertical
	var rect: Rect2 = menu._scroll.get_global_rect()
	var touch := InputEventScreenTouch.new()
	touch.index = 0
	touch.pressed = true
	touch.position = rect.get_center()
	menu._input(touch)
	var drag := InputEventScreenDrag.new()
	drag.index = 0
	drag.position = rect.get_center() - Vector2(0, 120)
	menu._input(drag)
	ok(menu._scroll.scroll_vertical > before, "le glissement tactile fait défiler")
	var release := InputEventScreenTouch.new()
	release.index = 0
	release.pressed = false
	release.position = drag.position
	menu._input(release)
	eq(menu._drag_touch, -1, "glissement terminé au relâchement")


func test_quit_button_asks_twice_before_closing() -> void:
	var menu: PauseMenu = add(PauseMenu.new())
	menu.open(false)
	menu._show_tab(3)
	await frames(2)
	var quit := find_button(menu, PauseMenu.QUIT_LABEL)
	ok(quit != null, "le menu de pause propose de quitter sur bureau")
	var fired := {"n": 0}
	menu.quit_requested.connect(func() -> void: fired["n"] += 1)
	quit.pressed.emit()
	eq(fired["n"], 0, "une seule pression ne ferme rien")
	eq(quit.text, PauseMenu.QUIT_CONFIRM_LABEL, "la première pression demande confirmation")
	quit.pressed.emit()
	eq(fired["n"], 1, "la seconde pression ferme le jeu")


func test_options_menu_alone_has_no_quit_button() -> void:
	var menu: PauseMenu = add(PauseMenu.new())
	menu.open(true)
	await frames(2)
	ok(find_button(menu, PauseMenu.QUIT_LABEL) == null, "les options seules ne quittent pas le jeu")
	ok(find_button(menu, "Mises à jour") != null, "les options restent accessibles")
