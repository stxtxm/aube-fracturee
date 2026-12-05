extends CanvasLayer
## Interface d'exploration : carte du héros (niveau, PV, XP, or, éclats),
## objectif courant + flèche de guidage, nom de zone, notifications, invite
## d'interaction. Tout se met à jour via les signaux de Game.

const UI = preload("res://engine/ui/ui_theme.gd")
const Icons = preload("res://engine/ui/icons.gd")
const MAX_TOASTS := 4

var world: Node
## Case visée par l'objectif (null = pas de flèche).
var target: Variant = null
var prompt_text := ""

var root: Control
var _name_label: Label
var _hp_bar: ProgressBar
var _hp_label: Label
var _xp_bar: ProgressBar
var _gold_label: Label
var _shard_label: Label
var _objective_panel: PanelContainer
var _objective_label: Label
var _zone_label: Label
var _toasts: VBoxContainer
var _prompt: PanelContainer
var _prompt_label: Label
var _arrow: Control
var _card: PanelContainer
var _shown_gold := 0
var _shown_hp := 0
var _gold_tween: Tween
var _time := 0.0
var _objective_text := ""


func _ready() -> void:
	layer = 20
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	_build_card()
	_build_objective()
	_arrow = Control.new()
	_arrow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_arrow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_arrow.draw.connect(_draw_arrow)
	root.add_child(_arrow)
	_zone_label = UI.outlined(UI.label("", 30, UI.GOLD_LIGHT), 8)
	_zone_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	UI.place(_zone_label, Rect2(0.5, 0.0, 0.5, 0.0), Rect2(-400, 130, 400, 180))
	_zone_label.modulate.a = 0.0
	root.add_child(_zone_label)
	_toasts = VBoxContainer.new()
	_toasts.add_theme_constant_override("separation", 8)
	_toasts.alignment = BoxContainer.ALIGNMENT_BEGIN
	UI.place(_toasts, Rect2(1.0, 0.0, 1.0, 0.0), Rect2(-420, 96, -18, 420))
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_toasts)
	_prompt = PanelContainer.new()
	var style := UI.panel_style(UI.NIGHT, UI.GOLD, 8, 2, 0.92)
	style.content_margin_top = 3
	style.content_margin_bottom = 3
	style.content_margin_left = 10
	style.content_margin_right = 10
	_prompt.add_theme_stylebox_override("panel", style)
	_prompt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_prompt_label = UI.label("", 18, UI.TEXT)
	# Pas de retour à la ligne automatique : sans largeur imposée, le panneau se
	# rétracterait sur la largeur d'un caractère et l'invite s'écrirait à la verticale.
	_prompt_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	_prompt.add_child(_prompt_label)
	_prompt.hide()
	root.add_child(_prompt)
	Game.changed.connect(_on_game_changed)
	Game.notified.connect(toast)
	_shown_gold = Game.gold
	_shown_hp = Game.hp
	_layout()
	refresh(false)


func _build_card() -> void:
	_card = PanelContainer.new()
	_card.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 12, 2, 0.88))
	UI.place(_card, Rect2(0, 0, 0, 0), Rect2(16, 14, 316, 14))
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_card)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 4)
	_card.add_child(box)
	var top := HBoxContainer.new()
	box.add_child(top)
	_name_label = UI.label("", 20, UI.TEXT)
	_name_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(_name_label)
	_hp_label = UI.label("", 17, UI.TEXT_DIM)
	top.add_child(_hp_label)
	_hp_bar = UI.bar(UI.HP_GREEN, 14)
	box.add_child(_hp_bar)
	_xp_bar = UI.bar(UI.XP, 5)
	box.add_child(_xp_bar)
	var bottom := HBoxContainer.new()
	bottom.add_theme_constant_override("separation", 6)
	box.add_child(bottom)
	bottom.add_child(_icon("coin"))
	_gold_label = UI.label("0", 18, UI.GOLD_LIGHT)
	_gold_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bottom.add_child(_gold_label)
	bottom.add_child(_icon("shard"))
	_shard_label = UI.label("0/3", 18, UI.DAWN_PINK)
	bottom.add_child(_shard_label)


func _build_objective() -> void:
	_objective_panel = PanelContainer.new()
	_objective_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 10, 2, 0.82))
	UI.place(_objective_panel, Rect2(0.5, 0, 0.5, 0), Rect2(-300, 14, 300, 14))
	_objective_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_objective_panel)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	row.alignment = BoxContainer.ALIGNMENT_CENTER
	_objective_panel.add_child(row)
	row.add_child(_icon("star"))
	_objective_label = UI.label("", 18, UI.TEXT)
	_objective_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_objective_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	row.add_child(_objective_label)
	_objective_panel.hide()


func _layout() -> void:
	if root == null or _card == null or _objective_panel == null or _objective_label == null or _zone_label == null or _toasts == null:
		return
	var size := root.get_viewport_rect().size
	var inset := UI.safe_insets(size)
	var left := maxf(16.0, inset.x)
	var top := maxf(16.0, inset.y)
	var right := maxf(16.0, inset.z)
	var bottom := maxf(16.0, inset.w)
	var available := maxf(size.x - left - right, 220.0)
	var compact := size.x < 800.0
	var card_width := minf(316.0, available)
	UI.place(_card, Rect2(0, 0, 0, 0), Rect2(left, top, left + card_width, top))
	var objective_width := minf(600.0, available)
	UI.place(_objective_panel, Rect2(0.5, 0, 0.5, 0), Rect2(-objective_width * 0.5, top + (128.0 if compact else 0.0), objective_width * 0.5, top + (128.0 if compact else 0.0)))
	_objective_label.custom_minimum_size.x = maxf(objective_width - 72.0, 0.0)
	var zone_width := minf(800.0, available)
	var zone_y := top + (220.0 if compact else 130.0)
	UI.place(_zone_label, Rect2(0.5, 0, 0.5, 0), Rect2(-zone_width * 0.5, zone_y, zone_width * 0.5, zone_y + 50.0))
	var toast_width := minf(400.0, available)
	var toast_y := minf(top + (card_width * 0.28 + 88.0 if compact else 80.0), maxf(size.y - bottom - 100.0, top))
	var toast_height := maxf(minf(420.0, size.y - bottom - toast_y), 80.0)
	UI.place(_toasts, Rect2(1, 0, 1, 0), Rect2(-right - toast_width, toast_y, -right, toast_y + toast_height))


func _icon(name: String) -> TextureRect:
	var rect := TextureRect.new()
	rect.texture = Icons.texture(name)
	rect.custom_minimum_size = Vector2(24, 24)
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	rect.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return rect


func refresh(animate: bool = true) -> void:
	_name_label.text = "%s  Nv %d" % [Game.hero_name(), Game.level]
	var max_hp := Game.max_hp()
	_hp_bar.max_value = max_hp
	_xp_bar.max_value = maxi(Game.xp_needed(), 1)
	_xp_bar.value = Game.xp
	UI.tint_bar(_hp_bar, UI.hp_color(float(Game.hp) / maxf(max_hp, 1)))
	if animate and Game.hp != _shown_hp:
		var tween := create_tween()
		tween.tween_property(_hp_bar, "value", float(Game.hp), 0.35).set_trans(Tween.TRANS_CUBIC)
		if Game.hp < _shown_hp:
			_punch(_card, Color(1.6, 0.6, 0.6))
	else:
		_hp_bar.value = Game.hp
	_shown_hp = Game.hp
	_hp_label.text = "PV %d/%d" % [Game.hp, max_hp]
	_shard_label.text = "%d/3" % Game.item_count("dawn_shard")
	if animate and Game.gold != _shown_gold:
		if _gold_tween != null and _gold_tween.is_valid():
			_gold_tween.kill()
		_gold_tween = create_tween()
		_gold_tween.tween_method(func(v: float) -> void: _gold_label.text = str(int(v)), float(_shown_gold), float(Game.gold), 0.45)
		_punch(_gold_label, UI.GOLD_LIGHT * 1.4)
	else:
		_gold_label.text = str(Game.gold)
	_shown_gold = Game.gold


func set_objective(text: String, target_cell: Variant) -> void:
	target = target_cell
	if text == _objective_text:
		return
	var first := _objective_text.is_empty()
	_objective_text = text
	_objective_panel.visible = not text.is_empty()
	_objective_label.text = text
	if text.is_empty() or first:
		return
	Audio.play_sfx("ui_open", 1.2, -6.0)
	_objective_panel.pivot_offset = _objective_panel.size * 0.5
	_objective_panel.scale = Vector2(1.15, 1.15)
	_objective_panel.modulate = Color(1.8, 1.6, 1.0)
	var tween := create_tween().set_parallel()
	tween.tween_property(_objective_panel, "scale", Vector2.ONE, 0.4).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(_objective_panel, "modulate", Color.WHITE, 0.6)


func show_zone(zone_name: String) -> void:
	_zone_label.text = "— %s —" % zone_name
	var tween := create_tween()
	tween.tween_property(_zone_label, "modulate:a", 1.0, 0.4)
	tween.tween_interval(1.6)
	tween.tween_property(_zone_label, "modulate:a", 0.0, 0.6)


func toast(text: String, icon: String = "") -> void:
	while _toasts.get_child_count() >= MAX_TOASTS:
		var old := _toasts.get_child(0)
		_toasts.remove_child(old)
		old.queue_free()
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.GOLD, 10, 2, 0.94))
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	if not icon.is_empty() and Icons.texture(icon) != null:
		row.add_child(_icon(icon))
	var label := UI.label(text, 18, UI.TEXT)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.custom_minimum_size.x = 0
	row.add_child(label)
	_toasts.add_child(panel)
	panel.modulate.a = 0.0
	var tween := panel.create_tween()
	tween.tween_property(panel, "modulate:a", 1.0, 0.2)
	tween.tween_interval(2.8)
	tween.tween_property(panel, "modulate:a", 0.0, 0.4)
	tween.tween_callback(panel.queue_free)


func set_prompt(text: String) -> void:
	prompt_text = text
	_prompt_label.text = "%s  %s" % [Controls.glyph("accept"), text] if not text.is_empty() else ""


func _on_game_changed(_what: String) -> void:
	refresh()


func _punch(node: Control, color: Color) -> void:
	node.pivot_offset = node.size * 0.5
	node.modulate = color
	var tween := node.create_tween().set_parallel()
	node.scale = Vector2(1.12, 1.12)
	tween.tween_property(node, "scale", Vector2.ONE, 0.3).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(node, "modulate", Color.WHITE, 0.4)


func _process(delta: float) -> void:
	_time += delta
	_arrow.queue_redraw()
	var show_prompt := visible and not prompt_text.is_empty() and world != null and world.player != null and Controls.device != Controls.TOUCH
	_prompt.visible = show_prompt
	if show_prompt:
		var at: Vector2 = world.cell_to_screen(world.facing_cell())
		var size := root.get_viewport_rect().size
		var inset := UI.safe_insets(size)
		var margin := Vector2(maxf(12.0, inset.x), maxf(12.0, inset.y))
		var desired := at + Vector2(-_prompt.size.x * 0.5, -96.0 + sin(_time * 4.0) * 2.0)
		_prompt.position = Vector2(clampf(desired.x, margin.x, size.x - _prompt.size.x - maxf(12.0, inset.z)), clampf(desired.y, margin.y, size.y - _prompt.size.y - maxf(12.0, inset.w)))


## Flèche de guidage : marqueur qui rebondit au-dessus de la cible si elle est
## visible, sinon flèche au bord de l'écran pointant vers elle.
func _draw_arrow() -> void:
	if target == null or world == null or world.player == null or not _objective_panel.visible:
		return
	var view := _arrow.get_viewport_rect().size
	var point: Vector2 = world.cell_to_screen(target)
	var margin := 70.0
	var inside := Rect2(Vector2(margin, margin + 60), view - Vector2(margin * 2, margin * 2 + 60)).has_point(point)
	var color := Color(UI.GOLD_LIGHT, 0.85 + 0.15 * sin(_time * 5.0))
	if inside:
		var tip := point + Vector2(0, -70 + sin(_time * 5.0) * 6.0)
		_arrow.draw_colored_polygon(PackedVector2Array([tip + Vector2(-12, -16), tip + Vector2(12, -16), tip]), color)
		_arrow.draw_polyline(PackedVector2Array([tip + Vector2(-12, -16), tip + Vector2(12, -16), tip, tip + Vector2(-12, -16)]), UI.NIGHT, 2.0)
		return
	var center := view * 0.5
	var dir := (point - center).normalized()
	var half := view * 0.5 - Vector2(margin, margin)
	var t := minf(half.x / maxf(absf(dir.x), 0.001), half.y / maxf(absf(dir.y), 0.001))
	var pos := center + dir * t + dir * sin(_time * 5.0) * 5.0
	var side := dir.orthogonal()
	var poly := PackedVector2Array([pos + dir * 22.0, pos - dir * 10.0 + side * 15.0, pos - dir * 3.0, pos - dir * 10.0 - side * 15.0])
	_arrow.draw_colored_polygon(poly, color)
	poly.append(poly[0])
	_arrow.draw_polyline(poly, UI.NIGHT, 2.5)
