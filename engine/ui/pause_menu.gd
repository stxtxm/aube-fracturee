extends CanvasLayer
## Menu de pause : Objets, Équipement, Statut, Options. Utilisable au doigt,
## à la manette (focus) et au clavier. B / Menu = fermer.

signal closed
signal title_requested
signal update_requested
signal quit_requested

const UI = preload("res://engine/ui/ui_theme.gd")
const Icons = preload("res://engine/ui/icons.gd")
const TABS := ["Objets", "Équipement", "Statut", "Options"]
const SLOT_NAMES := {"weapon": "Arme", "armor": "Armure", "charm": "Talisman"}
const QUIT_LABEL := "Quitter le jeu"
const QUIT_CONFIRM_LABEL := "Quitter sans sauvegarder ? Appuie encore"
const QUIT_CONFIRM_SECONDS := 4.0

var root: Control
var _panel: PanelContainer
var _row: BoxContainer
var _tabs: BoxContainer
var _tab_title: Label
var _tab_spacer: Control
var _resume_button: Button
var _tab_buttons: Array[Button] = []
var _content: VBoxContainer
var _info: Label
var _scroll: ScrollContainer
var _tab := 0
var _open := false
var _options_only := false
var _compact := false
var _quit_armed := false
# Glissement tactile sur le contenu : le ScrollContainer ne le reçoit pas
# quand le doigt démarre sur un bouton.
var _drag_touch := -1
var _drag_from := Vector2.ZERO
var _drag_scroll := 0


func _ready() -> void:
	layer = 60
	process_mode = Node.PROCESS_MODE_ALWAYS
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.03, 0.08, 0.72)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 16, 3, 0.97))
	root.add_child(_panel)
	_row = BoxContainer.new()
	_row.vertical = false
	_row.add_theme_constant_override("separation", 16)
	_panel.add_child(_row)
	_tabs = BoxContainer.new()
	_tabs.vertical = true
	_tabs.add_theme_constant_override("separation", 10)
	_row.add_child(_tabs)
	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.size_flags_vertical = Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation", 10)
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
	_info = UI.label("", 18, UI.TEXT_DIM)
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info.custom_minimum_size.y = 48
	right.add_child(_info)
	root.hide()
	_layout()


func _layout() -> void:
	if root == null or _panel == null or _row == null or _tabs == null:
		return
	var size := root.get_viewport_rect().size
	var portrait := size.y > size.x
	_compact = portrait or size.x < 760.0 or size.y < 500.0
	# En portrait on prend toute la hauteur utile : moins de contenu à faire défiler.
	UI.fit_center(_panel, Vector2(1080, minf(920.0, size.y) if portrait else 620), 14)
	_row.vertical = _compact
	_row.add_theme_constant_override("separation", 8 if _compact else 16)
	_tabs.vertical = not _compact
	_tabs.add_theme_constant_override("separation", 5 if _compact else 10)
	_tabs.custom_minimum_size = Vector2(0.0 if _compact else minf(230.0, _panel.size.x * 0.25), 0.0)
	if _tab_title != null:
		_tab_title.visible = not _compact
	if _tab_spacer != null:
		_tab_spacer.visible = not _compact
		_tab_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL if not _compact else 0
		_tab_spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL if _compact else 0
	if _resume_button != null:
		_resume_button.text = "Fermer  ×" if not _compact else "×"
		_resume_button.custom_minimum_size = Vector2(48 if _compact else 0, 48 if _compact else 56)
	for i in _tab_buttons.size():
		_tab_buttons[i].text = (["Sac", "Équip.", "Statut", "Options"][i] if _compact else TABS[i])
		_tab_buttons[i].custom_minimum_size = Vector2(0, 48 if _compact else 56)
		_tab_buttons[i].add_theme_font_size_override("font_size", 16 if _compact else 19)


func is_open() -> bool:
	return _open


func open(options_only: bool = false) -> void:
	_open = true
	_options_only = options_only
	_quit_armed = false
	root.show()
	_panel.pivot_offset = _panel.size * 0.5
	_panel.scale = Vector2(0.92, 0.92)
	_panel.modulate.a = 0.0
	var tween := create_tween().set_parallel().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(_panel, "scale", Vector2.ONE, 0.22)
	tween.tween_property(_panel, "modulate:a", 1.0, 0.15)
	Audio.play_sfx("ui_open")
	_build_tabs()
	_show_tab(3 if options_only else 0)


func close() -> void:
	if not _open:
		return
	_open = false
	Audio.play_sfx("ui_close")
	root.hide()
	closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if not _open:
		return
	if event.is_action_pressed("cancel") or event.is_action_pressed("menu"):
		get_viewport().set_input_as_handled()
		close()


## Fait défiler le contenu au doigt, même quand le glissement démarre sur un
## bouton ou un curseur. Les événements ne sont pas consommés : les boutons
## continuent de réagir au toucher.
func _input(event: InputEvent) -> void:
	if not _open or _scroll == null:
		return
	if event is InputEventScreenTouch:
		if event.pressed and _drag_touch < 0 and _scroll.get_global_rect().has_point(event.position):
			_drag_touch = event.index
			_drag_from = event.position
			_drag_scroll = _scroll.scroll_vertical
		elif not event.pressed and event.index == _drag_touch:
			_drag_touch = -1
	elif event is InputEventScreenDrag and event.index == _drag_touch:
		_scroll.scroll_vertical = drag_scroll(_drag_scroll, _drag_from.y, event.position.y)


## Position de défilement après un glissement vertical (pure, testable).
static func drag_scroll(start: int, from_y: float, to_y: float) -> int:
	return maxi(start - int(round(to_y - from_y)), 0)


func _build_tabs() -> void:
	_clear(_tabs)
	_tab_buttons.clear()
	_tab_title = UI.outlined(UI.label("Menu" if not _options_only else "Options", 28, UI.GOLD_LIGHT), 6)
	_tabs.add_child(_tab_title)
	if not _options_only:
		for i in TABS.size():
			var button := UI.button(TABS[i], Vector2(0, 56))
			button.pressed.connect(_show_tab.bind(i, true))
			_tab_buttons.append(button)
			_tabs.add_child(button)
	_tab_spacer = Control.new()
	_tab_spacer.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_tabs.add_child(_tab_spacer)
	_resume_button = UI.button("Reprendre" if not _options_only else "Retour", Vector2(0, 56))
	_resume_button.pressed.connect(close)
	_tabs.add_child(_resume_button)
	_layout()


func _show_tab(index: int, focus_content: bool = false) -> void:
	_tab = index
	_clear(_content)
	_info.text = ""
	match index:
		0:
			_build_items()
		1:
			_build_equipment()
		2:
			_build_status()
		3:
			_build_options()
	if not _options_only:
		for i in TABS.size():
			var button: Button = _tabs.get_child(i + 1)
			button.add_theme_color_override("font_color", UI.GOLD_LIGHT if i == index else UI.TEXT)
	await get_tree().process_frame
	var target: Control = _first_focusable(_content) if focus_content else null
	if target == null:
		target = _tabs.get_child(index + 1) if not _options_only else _first_focusable(_content)
	if target != null:
		target.grab_focus()
	if focus_content:
		Audio.play_sfx("ui_move", 1.0, -6.0)


func _build_items() -> void:
	_content.add_child(_header("Objets"))
	var any := false
	for id in Content.items:
		if Game.item_count(id) <= 0:
			continue
		var item := Content.item(id)
		if not ["consumable", "key"].has(str(item.get("kind"))):
			continue
		any = true
		var button := _item_button(id, "×%d" % Game.item_count(id))
		button.focus_entered.connect(func() -> void: _info.text = str(item.get("desc", "")))
		button.pressed.connect(func() -> void:
			if item.get("kind") != "consumable":
				_info.text = str(item.get("desc", ""))
				return
			var result := Game.use_item(id)
			_info.text = str(result["text"])
			if result["ok"]:
				Audio.play_sfx("heal")
				Controls.vibrate("light")
				_show_tab(0, true)
			else:
				Audio.play_sfx("ui_error")
		)
		_content.add_child(button)
	if not any:
		_content.add_child(UI.label("Ton sac est vide.", 19, UI.TEXT_DIM))


func _build_equipment() -> void:
	for slot in Game.SLOTS:
		var card := PanelContainer.new()
		card.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 12, 1, 0.78))
		var group := VBoxContainer.new()
		group.add_theme_constant_override("separation", 6)
		card.add_child(group)
		var heading := HBoxContainer.new()
		heading.add_child(_header(SLOT_NAMES[slot]))
		var equipped_id := Game.equipped(slot)
		var equipped_text := "Porté · %s" % Content.item(equipped_id).get("name", equipped_id) if not equipped_id.is_empty() else "Aucun équipement"
		var current := UI.label(equipped_text, 16, UI.TEXT_DIM)
		current.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		current.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		heading.add_child(current)
		group.add_child(heading)
		var owned := false
		for id in Content.items:
			var item := Content.item(id)
			if item.get("kind") != slot or Game.item_count(id) <= 0:
				continue
			owned = true
			var equipped: bool = Game.equipped(slot) == id
			var button := _item_button(id, "Équipé" if equipped else _stats_text(item))
			if equipped:
				button.add_theme_color_override("font_color", UI.GOLD_LIGHT)
			button.focus_entered.connect(func() -> void: _info.text = "%s · %s" % [item.get("desc", ""), _stats_text(item)])
			button.pressed.connect(func() -> void:
				if Game.equipped(slot) == id:
					Game.unequip(slot)
				else:
					Game.equip(id)
				Audio.play_sfx("buff" if Game.equipped(slot) == id else "ui_cancel")
				Controls.vibrate("light")
				_show_tab(1, true)
			)
			group.add_child(button)
		if not owned:
			group.add_child(UI.label("Aucun objet dans cette catégorie.", 17, UI.TEXT_DIM))
		_content.add_child(card)


func _build_status() -> void:
	_content.add_child(_header("%s · Niveau %d" % [Game.hero_name(), Game.level]))
	var lines := [
		"PV  %d / %d" % [Game.hp, Game.max_hp()],
		"Attaque  %d      Défense  %d" % [Game.atk(), Game.defense()],
		"Élan max  %d      Critique  %d %%" % [Game.max_ap(), int(round(Game.crit_chance() * 100.0))],
		"XP  %d / %d" % [Game.xp, Game.xp_needed()] if Game.level < Game.max_level() else "Niveau maximum",
		"Éclats d'aube  %d / 3      Or  %d" % [Game.item_count("dawn_shard"), Game.gold],
		"Temps de jeu  %s" % _time_text(int(Game.playtime)),
	]
	for line in lines:
		var line_label := UI.label(line, 18 if _compact else 19, UI.TEXT)
		line_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_content.add_child(line_label)
	_content.add_child(_header("Techniques"))
	for id in Content.skills:
		var skill := Content.skill(id)
		var known := int(skill.get("level", 1)) <= Game.level
		var text := "%s  ·  %d Élan" % [skill.get("name", id), int(skill.get("ap", 0))] if known else "???  (niveau %d)" % int(skill.get("level", 1))
		var label := UI.label(text, 19, UI.GOLD_LIGHT if known else UI.TEXT_DIM)
		_content.add_child(label)
		if known:
			var desc := UI.label("    " + str(skill.get("desc", "")), 16, UI.TEXT_DIM)
			desc.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			_content.add_child(desc)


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
	_info.text = "La partie se sauvegarde aux stèles d'aube et après chaque fissure refermée."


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
	panel.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 12, 1, 0.78))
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


func _item_button(id: String, right_text: String) -> Button:
	var item := Content.item(id)
	var button := UI.button("%s    %s" % [item.get("name", id), right_text], Vector2(0, 50), 19)
	button.icon = Icons.texture(str(item.get("icon", "")))
	button.expand_icon = false
	button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	button.add_theme_constant_override("icon_max_width", 32)
	button.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	return button


func _header(text: String) -> Label:
	var label := UI.outlined(UI.label(text, 22, UI.GOLD), 4)
	return label


static func _stats_text(item: Dictionary) -> String:
	var names := {"atk": "ATQ", "def": "DÉF", "max_hp": "PV", "max_ap": "Élan", "crit": "CRIT"}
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
