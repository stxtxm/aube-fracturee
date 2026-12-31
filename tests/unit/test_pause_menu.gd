extends "res://tests/lib/test_case.gd"
## Menu de pause : mise en page selon l'écran, défilement au doigt, journal, sac et
## fermeture sur bureau.

const PauseMenu = preload("res://engine/ui/pause_menu.gd")
const UpdatePanel = preload("res://scripts/update_panel.gd")


func after_each() -> void:
	tree.root.size = Vector2i(1280, 720)
	Input.emulate_touch_from_mouse = false


func _menu(size: Vector2i, options_only: bool = false) -> PauseMenu:
	tree.root.size = size
	await frames(2)
	var menu: PauseMenu = add(PauseMenu.new())
	menu.open(options_only)
	await frames(2)
	return menu


func test_layout_follows_the_screen() -> void:
	var desktop: PauseMenu = await _menu(Vector2i(1280, 720))
	ok(not desktop._compact and not desktop._row.vertical, "bureau : onglets écrits, en colonne")
	eq(desktop._tab_buttons[0].text, "Journal", "libellés visibles")
	var phone: PauseMenu = await _menu(Vector2i(540, 1212))
	ok(phone._compact and phone._row.vertical, "téléphone debout : barre d'icônes en haut")
	eq(phone._tab_buttons[0].text, "", "icônes seules")
	ok(phone._panel.size.y > 1000.0, "le panneau occupe la hauteur")
	var landscape: PauseMenu = await _menu(Vector2i(1212, 540))
	ok(landscape._compact and not landscape._row.vertical, "téléphone couché : icônes en colonne")
	for menu: PauseMenu in [desktop, phone, landscape]:
		eq(menu._tab_buttons.size(), PauseMenu.TABS.size(), "tous les onglets sont là")


func test_list_scrolls_under_the_finger() -> void:
	var menu: PauseMenu = await _menu(Vector2i(540, 960), true)
	Input.emulate_touch_from_mouse = true  # écran tactile
	menu._content.custom_minimum_size.y = 5000.0
	var button := find_button(menu, "Mises à jour")
	var fired := {"n": 0}
	menu.update_requested.connect(func() -> void: fired["n"] += 1)
	await frames(2)
	menu._scroll.ensure_control_visible(button)
	await frames(2)
	var before := menu._scroll.scroll_vertical
	var at: Vector2 = button.get_global_rect().get_center()
	_mouse(at, true)
	for i in 6:
		var motion := InputEventMouseMotion.new()
		motion.position = at - Vector2(0, 20 * (i + 1))
		motion.global_position = motion.position
		motion.relative = Vector2(0, -20)
		motion.button_mask = MOUSE_BUTTON_MASK_LEFT
		tree.root.push_input(motion, true)
		await tree.physics_frame
	_mouse(at - Vector2(0, 120), false)
	ok(menu._scroll.scroll_vertical > before + 60, "la liste suit le doigt, même posé sur un bouton")
	eq(fired["n"], 0, "et le bouton n'est pas pressé au passage")


func _mouse(at: Vector2, pressed: bool) -> void:
	var event := InputEventMouseButton.new()
	event.button_index = MOUSE_BUTTON_LEFT
	event.position = at
	event.global_position = at
	event.pressed = pressed
	tree.root.push_input(event, true)


func test_journal_chooses_the_followed_quest() -> void:
	Game.set_flag("reveil")
	Game.set_flag("bloc12_quete")
	var menu: PauseMenu = await _menu(Vector2i(1280, 720))
	eq(menu._content.get_child_count(), 2, "deux quêtes en cours")
	(menu._content.get_child(1) as Button).pressed.emit()
	eq(str(Game.tracked_quest()["id"]), "bloc12", "un appui suit la quête")


func test_bag_uses_items() -> void:
	Game.set_hp(5)
	var menu: PauseMenu = await _menu(Vector2i(1280, 720))
	await menu._show_tab(PauseMenu.Tab.ITEMS)
	var before := Game.item_count("injecteur")
	(menu._content.get_child(1) as Button).pressed.emit()
	ok(Game.hp > 5, "PV rendus")
	eq(Game.item_count("injecteur"), before - 1, "objet consommé")


func test_selection_stays_on_the_used_card() -> void:
	for id in ["pistolet", "veste", "gilet"]:
		Game.add_item(id)
	Game.equip("pistolet")
	Game.equip("veste")
	var menu: PauseMenu = await _menu(Vector2i(1212, 540))
	await menu._show_tab(PauseMenu.Tab.GEAR, true)
	var rank := menu._cards().size() - 1
	(menu._cards()[rank] as Button).grab_focus()
	(menu._cards()[rank] as Button).pressed.emit()
	await frames(3)
	eq(Game.equipped("armor"), "gilet", "le gilet est mis")
	ok((menu._cards()[rank] as Button).has_focus(), "la sélection n'a pas bougé : un second appui ne retire pas l'arme")


func test_going_back_up_shows_the_top_again() -> void:
	Game.gain_xp(20000)
	var menu: PauseMenu = await _menu(Vector2i(1212, 540))
	await menu._show_tab(PauseMenu.Tab.STATUS, true)
	for i in 4:
		await press("ui_down")
	ok(menu._scroll.scroll_vertical > 0, "la croix descend jusqu'aux dernières techniques")
	for i in 4:
		await press("ui_up")
	await frames(2)
	eq(menu._scroll.scroll_vertical, 0, "en remontant, les statistiques reviennent")


func test_quit_button_asks_twice_before_closing() -> void:
	var menu: PauseMenu = await _menu(Vector2i(1280, 720))
	menu._show_tab(PauseMenu.Tab.OPTIONS)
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
	var menu: PauseMenu = await _menu(Vector2i(1280, 720), true)
	ok(find_button(menu, PauseMenu.QUIT_LABEL) == null, "les options seules ne quittent pas le jeu")
	ok(find_button(menu, "Mises à jour") != null, "les options restent accessibles")


func test_focus_returns_where_it_was() -> void:
	var button: Button = add(Button.new())
	button.grab_focus()
	var menu: PauseMenu = await _menu(Vector2i(1280, 720), true)
	ok(not button.has_focus(), "le menu prend la sélection")
	menu.close()
	ok(button.has_focus(), "puis la rend à l'écran titre")
	var panel: UpdatePanel = add(UpdatePanel.new())
	panel.show_error("hors ligne")
	await frames(2)
	ok(panel.close_button.has_focus(), "même chose pour les mises à jour")
	await press("cancel")
	ok(not panel.is_open() and button.has_focus(), "que la manette sait refermer")
