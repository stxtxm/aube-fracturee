extends CanvasLayer
## Boutique (data/shops.json) : liste des articles disponibles selon les
## conditions, prix, quantité possédée, gain de stats. Un équipement acheté
## qui améliore l'emplacement est équipé automatiquement.
##   await shop_panel.open("mira")

signal closed

const UI = preload("res://engine/ui/ui_theme.gd")
const Icons = preload("res://engine/ui/icons.gd")
const PauseMenu = preload("res://engine/ui/pause_menu.gd")

var root: Control
var _panel: PanelContainer
var _title: Label
var _gold: Label
var _list: VBoxContainer
var _info: Label
var _shop: Dictionary = {}
var _open := false
var _compact := false


func _ready() -> void:
	layer = 60
	process_mode = Node.PROCESS_MODE_ALWAYS
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	var dim := ColorRect.new()
	dim.color = Color(0.02, 0.03, 0.08, 0.6)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 16, 3, 0.97))
	root.add_child(_panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	_panel.add_child(box)
	var top := HBoxContainer.new()
	box.add_child(top)
	_title = UI.outlined(UI.label("", 30, UI.GOLD_LIGHT), 6)
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(_title)
	var wallet := PanelContainer.new()
	wallet.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 12, 1, 0.9))
	top.add_child(wallet)
	var wallet_row := HBoxContainer.new()
	wallet_row.add_theme_constant_override("separation", 6)
	wallet.add_child(wallet_row)
	var coin := TextureRect.new()
	coin.texture = Icons.texture("coin")
	coin.custom_minimum_size = Vector2(30, 30)
	coin.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	coin.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	wallet_row.add_child(coin)
	_gold = UI.label("", 24, UI.GOLD_LIGHT)
	wallet_row.add_child(_gold)
	var divider := ColorRect.new()
	divider.color = UI.BORDER_SOFT
	divider.custom_minimum_size.y = 1
	divider.mouse_filter = Control.MOUSE_FILTER_IGNORE
	box.add_child(divider)
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	box.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 8)
	scroll.add_child(_list)
	_info = UI.label("", 18, UI.TEXT_DIM)
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info.custom_minimum_size.y = 40
	var info_panel := PanelContainer.new()
	info_panel.custom_minimum_size.y = 56
	info_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 10, 1, 0.85))
	info_panel.add_child(_info)
	box.add_child(info_panel)
	var leave := UI.button("Fermer  ·  B", Vector2(0, 56))
	leave.pressed.connect(close)
	box.add_child(leave)
	root.hide()
	_layout()


func _layout() -> void:
	if _panel == null or root == null:
		return
	var size := root.get_viewport_rect().size
	_compact = size.x < 760.0 or size.y < 500.0
	UI.fit_center(_panel, Vector2(860, 650), 16)


func is_open() -> bool:
	return _open


func open(shop_id: String) -> void:
	_shop = Content.shops.get(shop_id, {})
	_open = true
	_title.text = str(_shop.get("name", "Boutique"))
	root.show()
	Audio.play_sfx("ui_open")
	_panel.pivot_offset = _panel.size * 0.5
	_panel.scale = Vector2(0.92, 0.92)
	create_tween().tween_property(_panel, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	_rebuild(0)
	await closed


func close() -> void:
	if not _open:
		return
	_open = false
	Audio.play_sfx("ui_close")
	root.hide()
	closed.emit()


## Articles proposés actuellement (conditions évaluées).
func available_items() -> Array:
	var ids: Array = []
	for entry in _shop.get("items", []):
		if Game.check(entry.get("if")):
			ids.append(str(entry["item"]))
	return ids


func buy(id: String) -> bool:
	var item := Content.item(id)
	var price := int(item.get("price", 0))
	if not Game.spend_gold(price):
		Audio.play_sfx("ui_error")
		Controls.vibrate("medium")
		_info.text = "Pas assez d'or…"
		_shake(_gold)
		return false
	var upgrade := Game.is_upgrade(id)
	Game.add_item(id)
	Audio.play_sfx("coin")
	Controls.vibrate("light")
	if upgrade:
		Game.equip(id)
		Audio.play_sfx("buff")
		Game.notify("%s équipé !" % item.get("name", id), str(item.get("icon", "")))
	else:
		Game.notify("Acheté : %s" % item.get("name", id), str(item.get("icon", "")))
	return true


func _rebuild(focus_index: int) -> void:
	for child in _list.get_children():
		_list.remove_child(child)
		child.queue_free()
	_gold.text = str(Game.gold)
	var ids := available_items()
	for i in ids.size():
		var id: String = ids[i]
		var item := Content.item(id)
		var price := int(item.get("price", 0))
		var tag := ""
		if Game.SLOTS.has(str(item.get("kind"))):
			if Game.equipped(str(item["kind"])) == id or Game.item_count(id) > 0:
				tag = "  · possédé"
			elif Game.is_upgrade(id):
				tag = "  · ▲ mieux"
		else:
			tag = "  · ×%d" % Game.item_count(id)
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 6 if _compact else 10)
		row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var button := UI.button("%s%s" % [item.get("name", id), tag], Vector2(0, 58), 16 if _compact else 18)
		button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		button.icon = Icons.texture(str(item.get("icon", "")))
		button.alignment = HORIZONTAL_ALIGNMENT_LEFT
		button.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
		var price_label := UI.label("%d G" % price, 17 if _compact else 19, UI.GOLD_LIGHT if Game.gold >= price else UI.BAD)
		price_label.custom_minimum_size.x = 52 if _compact else 58
		price_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		price_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		row.add_child(button)
		row.add_child(price_label)
		var owned_equipment := Game.SLOTS.has(str(item.get("kind"))) and Game.item_count(id) > 0
		button.disabled = owned_equipment
		button.focus_entered.connect(func() -> void:
			var stats := PauseMenu._stats_text(item)
			_info.text = "%s%s" % [item.get("desc", ""), "  (" + stats + ")" if not stats.is_empty() else ""]
		)
		button.pressed.connect(func() -> void:
			if buy(id):
				_rebuild(i)
		)
		_list.add_child(row)
	await get_tree().process_frame
	if _list.get_child_count() > 0:
		var row: HBoxContainer = _list.get_child(clampi(focus_index, 0, _list.get_child_count() - 1))
		var target: Button = row.get_child(0)
		if target.disabled:
			for item_row in _list.get_children():
				var candidate: Button = item_row.get_child(0)
				if not candidate.disabled:
					target = candidate
					break
		target.grab_focus()


func _unhandled_input(event: InputEvent) -> void:
	if _open and (event.is_action_pressed("cancel") or event.is_action_pressed("menu")):
		get_viewport().set_input_as_handled()
		close()


func _shake(node: Control) -> void:
	var start := node.position
	var tween := node.create_tween()
	for i in 4:
		tween.tween_property(node, "position:x", start.x + (6 if i % 2 == 0 else -6), 0.04)
	tween.tween_property(node, "position", start, 0.04)
