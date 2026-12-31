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


func _ready() -> void:
	layer = 60
	process_mode = Node.PROCESS_MODE_ALWAYS
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	var dim := ColorRect.new()
	dim.color = Color(UI.NIGHT, 0.7)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.add_child(dim)
	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.HOT, 18, 2, 0.98))
	root.add_child(_panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 10)
	_panel.add_child(box)
	var top := HBoxContainer.new()
	box.add_child(top)
	_title = UI.title("", 24, UI.HOT.lightened(0.35))
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	top.add_child(_title)
	var wallet := PanelContainer.new()
	wallet.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 12, 1, 0.9))
	top.add_child(wallet)
	var wallet_row := HBoxContainer.new()
	wallet_row.add_theme_constant_override("separation", 6)
	wallet.add_child(wallet_row)
	wallet_row.add_child(UI.pixel_icon(Icons.texture("coin"), 26))
	_gold = UI.label("", 22, UI.GOLD_LIGHT)
	wallet_row.add_child(_gold)
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	box.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 8)
	scroll.add_child(_list)
	_info = UI.label("", 17, UI.TEXT_DIM)
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_info)
	var leave := UI.button("Fermer", Vector2(0, 56))
	leave.pressed.connect(close)
	box.add_child(leave)
	root.hide()
	_layout()


func _layout() -> void:
	if _panel == null or root == null:
		return
	var size := root.get_viewport_rect().size
	UI.fit_center(_panel, Vector2(820, minf(size.y, 900.0) if UI.portrait(size) else 650.0), 12)


func is_open() -> bool:
	return _open


func open(shop_id: String) -> void:
	_shop = Content.shops.get(shop_id, {})
	_open = true
	_title.text = str(_shop.get("name", "Boutique"))
	_info.text = ""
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
		_info.text = "Crédits insuffisants."
		_shake(_gold)
		return false
	Audio.play_sfx("coin")
	Controls.vibrate("light")
	var worn := Game.acquire(id)
	if worn:
		Audio.play_sfx("buff")
	_info.text = ("Équipé : %s" if worn else "Acheté : %s") % item.get("name", id)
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
		var equipment: bool = Game.SLOTS.has(str(item.get("kind")))
		var owned := Game.item_count(id)
		var desc := str(item.get("desc", ""))
		if equipment:
			desc = "%s · %s" % [PauseMenu._stats_text(item), desc]
			if owned == 0 and Game.is_upgrade(id):
				desc = "▲ " + desc
		elif owned > 0:
			desc += "  (sac : %d)" % owned
		var bought := equipment and owned > 0
		var button := UI.card_button(str(item["name"]), desc, Icons.texture(str(item.get("icon", ""))), "possédé" if bought else "%d cr" % price, 2, bought)
		if not bought and Game.gold < price:
			button.modulate = Color(1.0, 0.75, 0.78, 0.8)
		button.pressed.connect(func() -> void:
			if buy(id):
				_rebuild(i)
		)
		_list.add_child(button)
	await get_tree().process_frame
	for i in _list.get_child_count():
		var target: Button = _list.get_child((focus_index + i) % _list.get_child_count())
		if not target.disabled:
			target.grab_focus()
			break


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
