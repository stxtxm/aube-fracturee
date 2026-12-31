extends CanvasLayer
## Menu de pause : Journal, Carte, Sac, Équipement, Statut, Options. Utilisable au
## doigt, à la manette (focus) et au clavier. B / Menu = fermer.
## Grand écran : onglets en colonne ; téléphone : barre d'icônes en haut.

signal closed
signal title_requested
signal update_requested
signal quit_requested

const UI = preload("res://engine/ui/ui_theme.gd")
const Icons = preload("res://engine/ui/icons.gd")
const MapView = preload("res://engine/world/map_view.gd")

enum Tab { JOURNAL, MAP, ITEMS, GEAR, STATUS, OPTIONS }
const TABS := ["Journal", "Carte", "Sac", "Équipement", "Statut", "Options"]
const TAB_ICONS := ["scroll", "map", "bag", "shield", "person", "gear"]
const SLOT_NAMES := {"weapon": "Arme laser", "armor": "Protection", "charm": "Module"}
const QUIT_LABEL := "Quitter le jeu"
const QUIT_CONFIRM_LABEL := "Quitter sans sauvegarder ? Appuie encore"
const QUIT_CONFIRM_SECONDS := 4.0
## Couleurs des tuiles sur la carte (index = MapView.Tile) : le sombre bloque, la voie brille.
const MAP_COLORS := {
	MapView.Tile.GRASS: "#262b52", MapView.Tile.FLOWER: "#2b315c", MapView.Tile.SAND: "#343a68",
	MapView.Tile.TALL: "#5b2f74", MapView.Tile.PATH: "#2f7f9e", MapView.Tile.DOOR: "#0f1028",
	MapView.Tile.WATER: "#0d1838", MapView.Tile.TREE: "#14162f", MapView.Tile.WALL: "#0f1028",
	MapView.Tile.ROOF: "#0b0c1f", MapView.Tile.SIGN: "#14162f",
}

## Monde exploré (fourni par game_root) : sert à l'onglet Carte.
var world: Node
var root: Control
var _panel: PanelContainer
var _row: BoxContainer
var _tabs: BoxContainer
var _tab_buttons: Array[Button] = []
var _close_button: Button
var _content: VBoxContainer
var _info: Label
var _scroll: ScrollContainer
var _tab := 0
var _open := false
var _options_only := false
var _compact := false
var _quit_armed := false
var _focus_before: Control


func _ready() -> void:
	layer = 60
	process_mode = Node.PROCESS_MODE_ALWAYS
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	var dim := ColorRect.new()
	dim.color = Color(UI.NIGHT, 0.78)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 18, 2, 0.98))
	root.add_child(_panel)
	_row = BoxContainer.new()
	_row.add_theme_constant_override("separation", 12)
	_panel.add_child(_row)
	_tabs = BoxContainer.new()
	_tabs.add_theme_constant_override("separation", 6)
	_row.add_child(_tabs)
	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation", 8)
	_row.add_child(right)
	_scroll = ScrollContainer.new()
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.follow_focus = true
	right.add_child(_scroll)
	_content = VBoxContainer.new()
	_content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_content.add_theme_constant_override("separation", 8)
	_scroll.add_child(_content)
	# En remontant à la croix, ce qui précède la première fiche (les statistiques…) revient aussi.
	get_viewport().gui_focus_changed.connect(func(control: Control) -> void:
		if Input.is_action_pressed("ui_up") and control == _first_focusable(_content):
			_scroll.set_deferred("scroll_vertical", 0)
	)
	_info = UI.label("", 16, UI.TEXT_DIM)
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	right.add_child(_info)
	root.hide()
	_layout()


func _layout() -> void:
	if root == null or _panel == null or _row == null or _tabs == null:
		return
	var size := root.get_viewport_rect().size
	_compact = UI.portrait(size) or UI.compact(size)
	UI.fit_center(_panel, Vector2(1080, size.y if _compact else 640.0), 10 if _compact else 16)
	# Téléphone couché : peu de hauteur, les onglets restent en colonne d'icônes.
	_row.vertical = UI.portrait(size)
	_tabs.vertical = not _row.vertical
	_tabs.custom_minimum_size.x = 0.0 if _compact else 220.0
	for i in _tab_buttons.size():
		var button := _tab_buttons[i]
		button.text = "" if _compact else TABS[i]
		button.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER if _compact else HORIZONTAL_ALIGNMENT_LEFT
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.size_flags_vertical = Control.SIZE_EXPAND_FILL if _compact and _tabs.vertical else Control.SIZE_FILL
		button.custom_minimum_size = Vector2(62 if _compact else 0, 54)
	if _close_button != null:
		_close_button.text = "×" if _compact else ("Retour" if _options_only else "Reprendre")
		_close_button.custom_minimum_size.x = 56.0 if _compact else 0.0
		_close_button.add_theme_font_size_override("font_size", 32 if _compact else 19)


func is_open() -> bool:
	return _open


func open(options_only: bool = false) -> void:
	_open = true
	_options_only = options_only
	_quit_armed = false
	_focus_before = root.get_viewport().gui_get_focus_owner()
	root.show()
	_panel.pivot_offset = _panel.size * 0.5
	_panel.scale = Vector2(0.96, 0.96)
	_panel.modulate.a = 0.0
	var tween := create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tween.tween_property(_panel, "scale", Vector2.ONE, 0.18)
	tween.tween_property(_panel, "modulate:a", 1.0, 0.12)
	Audio.play_sfx("ui_open")
	_build_tabs()
	_show_tab(Tab.OPTIONS if options_only else _tab)


func close() -> void:
	if not _open:
		return
	_open = false
	Audio.play_sfx("ui_close")
	root.hide()
	if is_instance_valid(_focus_before) and _focus_before.is_visible_in_tree():
		_focus_before.grab_focus()  # l'écran titre, au clavier ou à la manette
	closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if not _open:
		return
	if event.is_action_pressed("cancel") or event.is_action_pressed("menu"):
		get_viewport().set_input_as_handled()
		close()


func _build_tabs() -> void:
	_clear(_tabs)
	_tab_buttons.clear()
	if not _options_only:
		for i in TABS.size():
			var button := UI.button("", Vector2(0, 54))
			button.icon = Icons.texture(TAB_ICONS[i])
			button.expand_icon = true
			button.add_theme_constant_override("icon_max_width", 32)
			button.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
			button.alignment = HORIZONTAL_ALIGNMENT_LEFT
			button.tooltip_text = TABS[i]
			button.pressed.connect(_show_tab.bind(i, true))
			_tab_buttons.append(button)
			_tabs.add_child(button)
	_close_button = UI.button("", Vector2(0, 54))
	_close_button.pressed.connect(close)
	_tabs.add_child(_close_button)
	_layout()


func _show_tab(index: int, focus_content: bool = false) -> void:
	# Fiche qui vient de servir (objet équipé, quête suivie…) : la sélection et la page y restent.
	var used := _cards().find(root.get_viewport().gui_get_focus_owner()) if index == _tab else -1
	_tab = index
	_clear(_content)
	if used < 0:
		_scroll.scroll_vertical = 0
	_info.text = ""
	if _compact:
		_content.add_child(UI.title(TABS[index], 24, UI.ACCENT))
	match index:
		Tab.JOURNAL:
			_build_journal()
		Tab.MAP:
			_build_map()
		Tab.ITEMS:
			_build_items()
		Tab.GEAR:
			_build_equipment()
		Tab.STATUS:
			_build_status()
		Tab.OPTIONS:
			_build_options()
	_info.visible = not _info.text.is_empty()
	for i in _tab_buttons.size():
		var selected := i == index
		_tab_buttons[i].add_theme_color_override("font_color", UI.ACCENT if selected else UI.TEXT)
		_tab_buttons[i].self_modulate = Color.WHITE if selected else Color(0.72, 0.72, 0.85)
	await get_tree().process_frame
	var target: Control = _first_focusable(_content) if focus_content else null
	if used >= 0 and target != null:
		target = _cards()[mini(used, _cards().size() - 1)]
	if target == null:
		target = _tab_buttons[index] if not _options_only else _first_focusable(_content)
	if target != null:
		target.grab_focus()
	if focus_content:
		Audio.play_sfx("ui_move", 1.0, -6.0)


func _cards() -> Array[Node]:
	return _content.find_children("*", "Button", true, false)


## Quêtes : un appui suit la quête (flèche et panneau du HUD).
func _build_journal() -> void:
	var tracked: Dictionary = Game.tracked_quest()
	for quest in Game.quests():
		var followed: bool = quest == tracked
		var step := Game.format_text(str(Game.quest_step(quest).get("text", "")))
		var button := UI.card_button(str(quest["name"]), step, Icons.texture("star" if followed else "scroll"), "Suivie" if followed else "Suivre", 2)
		button.pressed.connect(func() -> void:
			Game.set_flag("suivi", str(quest["id"]))
			_show_tab(Tab.JOURNAL, true)
		)
		_content.add_child(button)
	var finished := Game.quests(true)
	if not finished.is_empty():
		_content.add_child(_header("Terminées"))
		for quest in finished:
			_content.add_child(UI.label("◆  %s" % quest["name"], 17, UI.TEXT_DIM))
	_info.text = "Touche une quête pour que la flèche t'y conduise."


## Plan du quartier : héros, cible de la quête, passages, bornes et commerces.
func _build_map() -> void:
	if world == null or world.player == null:
		return
	_content.add_child(_header(str(world.map_data.get("name", ""))))
	var image := Image.create(world.size.x, world.size.y, false, Image.FORMAT_RGB8)
	for y: int in world.size.y:
		for x: int in world.size.x:
			image.set_pixel(x, y, Color(MAP_COLORS[world.tile_at(Vector2i(x, y))]))
	var plan := TextureRect.new()
	plan.texture = ImageTexture.create_from_image(image)
	plan.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	plan.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	plan.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	var view := root.get_viewport_rect().size
	plan.custom_minimum_size.y = minf((view.x - 70.0) * world.size.y / world.size.x, view.y - 260.0) if _compact else 430.0
	plan.draw.connect(_draw_map_marks.bind(plan))
	_content.add_child(plan)
	_info.text = "▲ toi    ◆ objectif    ● borne d'aube    ■ commerce    Bleu clair : la voie principale. Violet : parasites."


func _draw_map_marks(plan: TextureRect) -> void:
	var unit := minf(plan.size.x / world.size.x, plan.size.y / world.size.y)
	var origin := (plan.size - Vector2(world.size) * unit) * 0.5
	var place := func(cell: Vector2i) -> Vector2: return origin + (Vector2(cell) + Vector2(0.5, 0.5)) * unit
	var mark := maxf(unit * 0.8, 6.0)
	for id in world.nodes:
		var entity: Dictionary = world.entity_def(id)
		var at: Vector2 = place.call(world.entity_cell(id))
		match str(entity.get("kind")):
			"stele":
				plan.draw_circle(at, mark * 0.7, UI.GOLD_LIGHT)
			"shop":
				plan.draw_rect(Rect2(at - Vector2.ONE * mark * 0.6, Vector2.ONE * mark * 1.2), UI.GOOD)
			"exit":
				plan.draw_circle(at, mark * 0.6, UI.ACCENT)
				var text := str(Content.maps[entity["map"]].get("name", ""))
				var width := UI.FONT.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 15).x
				# Contre le bord du haut, le nom passe sous la sortie : le losange de l'objectif s'y pose souvent.
				var y := at.y - 10.0 if at.y > 30.0 else at.y + mark + 18.0
				var pos := Vector2(clampf(at.x - width * 0.5, 4.0, plan.size.x - width - 4.0), minf(y, plan.size.y - 4.0))
				plan.draw_string_outline(UI.FONT, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, 6, UI.NIGHT)
				plan.draw_string(UI.FONT, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, UI.ACCENT)
	var goal: Variant = world.guide_cell(Game.quest_step(Game.tracked_quest()).get("target"))
	if goal != null:
		var at: Vector2 = place.call(goal)
		plan.draw_colored_polygon(PackedVector2Array([at + Vector2(0, -mark), at + Vector2(mark, 0), at + Vector2(0, mark), at + Vector2(-mark, 0)]), UI.GOLD)
	var hero: Vector2 = place.call(world.player.cell)
	plan.draw_circle(hero, mark * 1.5, Color(UI.HOT, 0.35))
	plan.draw_colored_polygon(PackedVector2Array([hero + Vector2(0, -mark * 1.1), hero + Vector2(mark, mark * 0.8), hero + Vector2(-mark, mark * 0.8)]), Color.WHITE)


func _build_items() -> void:
	for kind: String in ["consumable", "key"]:
		var owned := Content.items.keys().filter(func(id: String) -> bool:
			return Game.item_count(id) > 0 and Content.item(id).get("kind") == kind)
		if owned.is_empty():
			continue
		_content.add_child(_header("Objets" if kind == "consumable" else "Souvenirs et clés"))
		for id: String in owned:
			var item := Content.item(id)
			var button := UI.card_button(str(item["name"]), str(item.get("desc", "")), Icons.texture(str(item.get("icon", ""))), "×%d" % Game.item_count(id), 2 if _compact else 1)
			if kind == "consumable":
				button.pressed.connect(_use_item.bind(id))
			_content.add_child(button)
	if _content.get_child_count() <= (1 if _compact else 0):
		_content.add_child(UI.label("Ton sac est vide.", 19, UI.TEXT_DIM))


func _use_item(id: String) -> void:
	var result := Game.use_item(id)
	if result["ok"]:
		Audio.play_sfx("heal")
		Controls.vibrate("light")
	else:
		Audio.play_sfx("ui_error")
	await _show_tab(Tab.ITEMS, true)
	_info.text = str(result["text"])
	_info.show()


func _build_equipment() -> void:
	for slot: String in Game.SLOTS:
		var section := _section(SLOT_NAMES[slot])
		var owned := Content.items.keys().filter(func(id: String) -> bool:
			return Content.item(id).get("kind") == slot and Game.item_count(id) > 0)
		for id: String in owned:
			var item := Content.item(id)
			var worn: bool = Game.equipped(slot) == id
			var button := UI.card_button(str(item["name"]), "%s · %s" % [_stats_text(item), item.get("desc", "")], Icons.texture(str(item.get("icon", ""))), "Équipé" if worn else "Équiper", 2 if _compact else 1)
			button.pressed.connect(func() -> void:
				if worn:
					Game.unequip(slot)
				else:
					Game.equip(id)
				Audio.play_sfx("ui_cancel" if worn else "buff")
				Controls.vibrate("light")
				_show_tab(Tab.GEAR, true)
			)
			_add_to_section(section, button)
		if owned.is_empty():
			_add_to_section(section, UI.label("Rien pour l'instant. Mira en vend.", 16, UI.TEXT_DIM))


func _build_status() -> void:
	var section := _section("%s · Niveau %d" % [Game.hero_name(), Game.level])
	var stats := GridContainer.new()
	stats.columns = 2 if _compact else 3
	stats.add_theme_constant_override("h_separation", 24)
	for pair: Array in [
		["PV", "%d / %d" % [Game.hp, Game.max_hp()]],
		["Attaque", str(Game.atk())],
		["Défense", str(Game.defense())],
		["Charge max", str(Game.max_ap())],
		["Critique", "%d %%" % roundi(Game.crit_chance() * 100.0)],
		["XP", "%d / %d" % [Game.xp, Game.xp_needed()] if Game.level < Game.max_level() else "maximum"],
		["Crédits", str(Game.gold)],
		["Prismes", "%d / 3" % Game.item_count("prisme")],
		["Temps de jeu", _time_text(int(Game.playtime))],
	]:
		var cell := HBoxContainer.new()
		cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var name_label := UI.label(pair[0], 17, UI.TEXT_DIM)
		name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		cell.add_child(name_label)
		cell.add_child(UI.label(pair[1], 18, UI.TEXT))
		stats.add_child(cell)
	_add_to_section(section, stats)
	var skills := _section("Techniques")
	for id in Content.skills:
		var skill := Content.skill(id)
		var known := int(skill.get("level", 1)) <= Game.level
		if known:
			_add_to_section(skills, UI.card_button(str(skill.get("name", id)), str(skill.get("desc", "")), null, "%d ◆" % int(skill.get("ap", 0)), 2 if _compact else 1))
		else:
			_add_to_section(skills, UI.card_button("???", "", null, "niveau %d" % int(skill.get("level", 1)), 1, true))


func _build_options() -> void:
	var sound := _section("Son")
	_add_to_section(sound, _slider("Musique", "music_volume"))
	_add_to_section(sound, _slider("Effets", "sfx_volume"))
	var gameplay := _section("Jeu")
	_add_to_section(gameplay, _toggle("Vibrations", "vibration"))
	_add_to_section(gameplay, _toggle("Aide au timing", "timing_assist"))
	var modes := {"auto": "Auto", "on": "Toujours", "off": "Jamais"}
	var touch_prefix := "Tactile" if _compact else "Commandes tactiles"
	var touch := UI.button("%s : %s" % [touch_prefix, modes.get(str(Settings.get_value("touch_controls")), "Auto")], Vector2(0, 52))
	touch.pressed.connect(func() -> void:
		var order := ["auto", "on", "off"]
		var next: String = order[(order.find(str(Settings.get_value("touch_controls"))) + 1) % order.size()]
		Settings.set_value("touch_controls", next)
		touch.text = "%s : %s" % [touch_prefix, modes[next]]
		Audio.play_sfx("ui_confirm")
	)
	_add_to_section(gameplay, touch)
	var system := _section("Système")
	var update := UI.button("Mises à jour", Vector2(0, 52))
	update.pressed.connect(func() -> void: update_requested.emit())
	_add_to_section(system, update)
	if not _options_only:
		var title := UI.button("Retour à l'écran titre", Vector2(0, 52))
		title.pressed.connect(func() -> void:
			close()
			title_requested.emit()
		)
		_add_to_section(system, title)
		if UI.shows_quit_button(Controls.is_mobile()):
			var quit := UI.button(QUIT_LABEL, Vector2(0, 52))
			quit.pressed.connect(_on_quit_pressed.bind(quit))
			_add_to_section(system, quit)
	_info.text = "La partie se sauvegarde aux bornes d'aube, à chaque changement de quartier et aux grands moments."


func _on_quit_pressed(button: Button) -> void:
	if not _quit_armed:
		# Deux pressions : quitter abandonne la progression depuis la dernière sauvegarde.
		_quit_armed = true
		button.text = QUIT_CONFIRM_LABEL
		button.add_theme_font_size_override("font_size", 16)
		button.add_theme_color_override("font_color", UI.BAD)
		Audio.play_sfx("ui_error")
		get_tree().create_timer(QUIT_CONFIRM_SECONDS).timeout.connect(_disarm_quit.bind(button))
		return
	Audio.play_sfx("ui_confirm")
	quit_requested.emit()


func _disarm_quit(button: Button) -> void:
	_quit_armed = false
	if is_instance_valid(button):
		button.text = QUIT_LABEL
		button.remove_theme_font_size_override("font_size")
		button.remove_theme_color_override("font_color")


func _section(text: String) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	panel.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 12, 1, 0.6))
	panel.mouse_filter = Control.MOUSE_FILTER_PASS  # sinon le doigt ne fait pas défiler la page
	var content := VBoxContainer.new()
	content.add_theme_constant_override("separation", 8)
	content.add_child(_header(text))
	panel.add_child(content)
	_content.add_child(panel)
	return panel


func _add_to_section(section: PanelContainer, control: Control) -> void:
	(section.get_child(0) as VBoxContainer).add_child(control)


func _slider(text: String, key: String) -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	var label := UI.label(text, 19, UI.TEXT)
	label.custom_minimum_size.x = 110 if _compact else 140
	row.add_child(label)
	var slider := HSlider.new()
	slider.min_value = 0.0
	slider.max_value = 1.0
	slider.step = 0.05
	slider.value = float(Settings.get_value(key))
	slider.custom_minimum_size = Vector2(110 if _compact else 200, 48)
	slider.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	slider.focus_mode = Control.FOCUS_ALL
	var value_label := UI.label("%d %%" % roundi(slider.value * 100.0), 18, UI.GOLD_LIGHT)
	value_label.custom_minimum_size.x = 52
	value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	slider.value_changed.connect(func(value: float) -> void:
		Settings.set_value(key, value)
		value_label.text = "%d %%" % roundi(value * 100.0)
		Audio.play_sfx("ui_move")
	)
	row.add_child(slider)
	row.add_child(value_label)
	return row


func _toggle(text: String, key: String) -> Button:
	var button := UI.button("", Vector2(0, 52))
	var update := func() -> void:
		var on := bool(Settings.get_value(key))
		button.text = "%s : %s" % [text, "Oui" if on else "Non"]
		button.add_theme_color_override("font_color", UI.GOOD if on else UI.TEXT_DIM)
	update.call()
	button.pressed.connect(func() -> void:
		Settings.set_value(key, not bool(Settings.get_value(key)))
		update.call()
		Audio.play_sfx("ui_confirm")
		if key == "vibration":
			Controls.vibrate("medium")
	)
	return button


func _header(text: String) -> Label:
	return UI.title(text, 19, UI.ACCENT)


static func _stats_text(item: Dictionary) -> String:
	var names := {"atk": "ATQ", "def": "DÉF", "max_hp": "PV", "max_ap": "Charge", "crit": "CRIT"}
	var parts: Array = []
	var stats: Dictionary = item.get("stats", {})
	for key in stats:
		var value: float = float(stats[key])
		parts.append("%s +%s" % [names.get(key, key), str(int(round(value * 100))) + "%" if key == "crit" else str(int(value))])
	return " ".join(parts)


static func _time_text(seconds: int) -> String:
	return "%dh%02d" % [seconds / 3600, (seconds / 60) % 60]


static func _clear(node: Node) -> void:
	for child in node.get_children():
		node.remove_child(child)
		child.queue_free()


static func _first_focusable(node: Node) -> Control:
	for child in node.get_children():
		if child is Button or child is HSlider:
			return child
		var nested := _first_focusable(child)
		if nested != null:
			return nested
	return null
