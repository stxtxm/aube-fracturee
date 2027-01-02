extends CanvasLayer
## Interface d'exploration : plaque du héros (niveau, PV, XP, crédits, clés),
## quête suivie + flèche de guidage, nom de zone, notifications, invite
## d'interaction. Tout se met à jour via les signaux de Game.

const UI = preload("res://engine/ui/ui_theme.gd")
const Icons = preload("res://engine/ui/icons.gd")
const MAX_TOASTS := 4

var world: Node
## Case visée par la quête suivie (null = pas de flèche).
var target: Variant = null
var prompt_text := ""

var root: Control
var _name_label: Label
var _level_label: Label
var _hp_bar: ProgressBar
var _hp_label: Label
var _xp_bar: ProgressBar
var _gold_label: Label
var _keys: HBoxContainer
var _keys_label: Label
var _objective_panel: PanelContainer
var _quest_label: Label
var _distance_label: Label
var _objective_label: Label
var _zone_label: Label
var _toasts: VBoxContainer
## Annonces reçues pendant une scène ou un combat, montrées au retour du HUD.
var _waiting_toasts: Array = []
var _prompt: PanelContainer
var _prompt_key: Label
var _prompt_label: Label
var _arrow: Control
var _card: PanelContainer
var _shown_gold := 0
var _shown_hp := 0
var _gold_tween: Tween
var _time := 0.0
var _objective_text := ""
## Cap de la flèche, lissé pour qu'elle tourne au lieu de sauter.
var _heading := 0.0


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
	_arrow.draw.connect(_draw_guides)
	root.add_child(_arrow)
	_zone_label = UI.outlined(UI.title("", 40, UI.TEXT), 10)
	_zone_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zone_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_zone_label.modulate.a = 0.0
	root.add_child(_zone_label)
	_toasts = VBoxContainer.new()
	_toasts.add_theme_constant_override("separation", 8)
	_toasts.alignment = BoxContainer.ALIGNMENT_BEGIN
	_toasts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_toasts)
	_prompt = PanelContainer.new()
	var style := UI.panel_style(0.92, 22)
	style.content_margin_left = 7
	style.content_margin_right = 18
	style.content_margin_top = 6
	style.content_margin_bottom = 6
	_prompt.add_theme_stylebox_override("panel", style)
	_prompt.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var prompt_row := HBoxContainer.new()
	prompt_row.add_theme_constant_override("separation", 10)
	_prompt.add_child(prompt_row)
	var key := PanelContainer.new()
	key.add_theme_stylebox_override("panel", UI.pill(UI.ACCENT))
	key.mouse_filter = Control.MOUSE_FILTER_IGNORE
	prompt_row.add_child(key)
	_prompt_key = UI.title("", 17, UI.NIGHT)
	key.add_child(_prompt_key)
	# Pas de retour à la ligne automatique : sans largeur imposée, le panneau se
	# rétracterait sur la largeur d'un caractère et l'invite s'écrirait à la verticale.
	_prompt_label = UI.title("", 18)
	_prompt_label.autowrap_mode = TextServer.AUTOWRAP_OFF
	prompt_row.add_child(_prompt_label)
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
	var style := UI.panel_style(0.8, 24)
	style.content_margin_left = 10
	style.content_margin_top = 9
	style.content_margin_bottom = 9
	_card.add_theme_stylebox_override("panel", style)
	_card.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_card)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	_card.add_child(row)
	row.add_child(UI.picture(Icons.texture("kael"), 62))
	var box := VBoxContainer.new()
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	box.alignment = BoxContainer.ALIGNMENT_CENTER
	box.add_theme_constant_override("separation", 5)
	row.add_child(box)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 6)
	box.add_child(top)
	_name_label = UI.title("", 18)
	top.add_child(_name_label)
	_level_label = UI.label("", 15, UI.TEXT_DIM)
	_level_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(_level_label)
	_keys = HBoxContainer.new()
	_keys.add_theme_constant_override("separation", 3)
	_keys.add_child(UI.picture(Icons.texture("cle"), 24))
	_keys_label = UI.title("", 16, UI.ACCENT_LIGHT)
	_keys.add_child(_keys_label)
	top.add_child(_keys)
	top.add_child(UI.picture(Icons.texture("coin"), 24))
	_gold_label = UI.title("0", 16, UI.ACCENT_LIGHT)
	top.add_child(_gold_label)
	var life := HBoxContainer.new()
	life.add_theme_constant_override("separation", 10)
	box.add_child(life)
	_hp_bar = UI.bar(UI.HP_GREEN, 12)
	_hp_bar.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_hp_bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	life.add_child(_hp_bar)
	_hp_label = UI.title("", 15)
	life.add_child(_hp_label)
	_xp_bar = UI.bar(UI.XP, 4)
	box.add_child(_xp_bar)


func _build_objective() -> void:
	_objective_panel = PanelContainer.new()
	var style := UI.panel_style(0.8, 20)
	style.content_margin_top = 9
	style.content_margin_bottom = 10
	_objective_panel.add_theme_stylebox_override("panel", style)
	_objective_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_objective_panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 1)
	_objective_panel.add_child(box)
	var top := HBoxContainer.new()
	box.add_child(top)
	_quest_label = UI.title("", 14, UI.ACCENT)
	_quest_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(_quest_label)
	_distance_label = UI.title("", 14, UI.TEXT_DIM)
	top.add_child(_distance_label)
	_objective_label = UI.label("", 18, UI.TEXT)
	_objective_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.add_child(_objective_label)
	_objective_panel.hide()


func _layout() -> void:
	if root == null or _card == null or _objective_panel == null or _zone_label == null or _toasts == null:
		return
	var size := root.get_viewport_rect().size
	var inset := UI.safe_insets(size)
	var left := maxf(12.0, inset.x)
	var top := maxf(12.0, inset.y)
	var right := size.x - maxf(12.0, inset.z)
	var card_width := minf(330.0, right - left - 90.0)
	UI.place(_card, Rect2(0, 0, 0, 0), Rect2(left, top, left + card_width, top))
	# La quête passe sous la plaque en portrait, à sa droite sinon (sans toucher le bouton ☰).
	var objective := Rect2(left, top + 92.0, right - left, 0.0)
	if not UI.portrait(size):
		var width := minf(560.0, right - 90.0 - left - card_width - 14.0)
		objective = Rect2(maxf(left + card_width + 14.0, (size.x - width) * 0.5), top, width, 0.0)
	UI.place(_objective_panel, Rect2(0, 0, 0, 0), Rect2(objective.position.x, objective.position.y, objective.end.x, objective.position.y))
	_objective_label.custom_minimum_size.x = maxf(objective.size.x - 40.0, 100.0)
	var below := UI.hud_cover(size).x
	UI.place(_zone_label, Rect2(0, 0, 0, 0), Rect2(left, below + 20.0, right, below + 70.0))
	if UI.portrait(size):
		below += 80.0  # le nom du quartier prend toute la largeur : les notifications passent dessous
	UI.place(_toasts, Rect2(0, 0, 0, 0), Rect2(right - minf(380.0, right - left), below, right, below + 300.0))


func refresh(animate: bool = true) -> void:
	_name_label.text = Game.hero_name()
	_level_label.text = "Nv %d" % Game.level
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
	_hp_label.text = "%d/%d" % [Game.hp, max_hp]
	_keys.visible = Game.item_count("cle") > 0
	_keys_label.text = "%d/3" % Game.item_count("cle")
	if animate and Game.gold != _shown_gold:
		if _gold_tween != null and _gold_tween.is_valid():
			_gold_tween.kill()
		_gold_tween = create_tween()
		_gold_tween.tween_method(func(v: float) -> void: _gold_label.text = str(int(v)), float(_shown_gold), float(Game.gold), 0.45)
		_punch(_gold_label, UI.ACCENT_LIGHT * 1.4)
	else:
		_gold_label.text = str(Game.gold)
	_shown_gold = Game.gold


func set_objective(text: String, target_cell: Variant, quest_name: String = "") -> void:
	target = target_cell
	_quest_label.text = quest_name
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
	_zone_label.text = zone_name
	var tween := create_tween()
	tween.tween_property(_zone_label, "modulate:a", 1.0, 0.4)
	tween.tween_interval(1.6)
	tween.tween_property(_zone_label, "modulate:a", 0.0, 0.6)


func toast(text: String, icon: String = "") -> void:
	if not visible:
		_waiting_toasts.append([text, icon])
		return
	while _toasts.get_child_count() >= MAX_TOASTS:
		var old := _toasts.get_child(0)
		_toasts.remove_child(old)
		old.queue_free()
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UI.panel_style(0.92, 18))
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	if not icon.is_empty() and Icons.texture(icon) != null:
		row.add_child(UI.picture(Icons.texture(icon), 34))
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
	_prompt_key.text = Controls.glyph("accept")
	_prompt_label.text = text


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
	if visible and not _waiting_toasts.is_empty() and _toasts.get_child_count() < MAX_TOASTS:
		toast.callv(_waiting_toasts.pop_front())
	_arrow.queue_redraw()
	var steps: int = world.route_to(target).size() - 1 if target != null and world != null and world.player != null else 0
	_distance_label.text = "%d m" % steps if steps > 0 else ""
	var show_prompt: bool = visible and not prompt_text.is_empty() and world != null and world.player != null and world.controllable and Controls.device != Controls.TOUCH
	_prompt.visible = show_prompt
	if show_prompt:
		var at: Vector2 = world.cell_to_screen(world.facing_cell())
		var size := root.get_viewport_rect().size
		var inset := UI.safe_insets(size)
		var margin := Vector2(maxf(12.0, inset.x), maxf(12.0, inset.y))
		var desired := at + Vector2(-_prompt.size.x * 0.5, -96.0 + sin(_time * 4.0) * 2.0)
		_prompt.reset_size()
		_prompt.position = Vector2(clampf(desired.x, margin.x, size.x - _prompt.size.x - maxf(12.0, inset.z)), clampf(desired.y, margin.y, size.y - _prompt.size.y - maxf(12.0, inset.w)))


## Guidage : nom des sorties visibles, repère au-dessus de la cible si elle est à
## l'écran, sinon flèche autour du héros qui suit le chemin praticable.
func _draw_guides() -> void:
	if world == null or world.player == null or not world.controllable:
		return
	var screen := Rect2(Vector2.ZERO, _arrow.get_viewport_rect().size)
	var goal: Vector2 = world.get_viewport().get_canvas_transform() * world.above(target) if target != null else Vector2.ZERO
	for exit in world.exits():
		var cells: Array = world.cells_of(exit)
		var at: Vector2 = (world.cell_to_screen(cells[0]) + world.cell_to_screen(cells[-1])) * 0.5
		if target != null and cells.has(target):
			goal = at  # le repère se pose au-dessus du nom de la sortie, pas dessus
		if screen.has_point(at):
			_draw_exit_name(at, str(Content.maps[exit["map"]].get("name", "")), screen)
	if target == null or not _objective_panel.visible:
		return
	var color := UI.ACCENT
	# Trop près des plaques du HUD, le repère s'y perdrait : la flèche prend le relais.
	if screen.grow(-40.0).has_point(goal) and goal.y - 102.0 > UI.hud_cover(screen.size).x:
		var tip := goal + Vector2(0, -80 + sin(_time * 5.0) * 6.0)
		_draw_chevron(tip, PI * 0.5, color)
		return
	if world.guide != null:
		return  # la petite lumière montre déjà le chemin
	var route: Array[Vector2i] = world.route_to(target)
	var next: Vector2i = route[mini(6, route.size() - 1)] if not route.is_empty() else target
	var hero: Vector2 = world.get_viewport().get_canvas_transform() * world.player.global_position
	var heading: float = (world.cell_to_screen(next) - hero).angle()
	if not is_finite(heading):
		return  # fenêtre réduite à rien : un cap invalide le resterait pour toujours
	_heading = lerp_angle(_heading, heading, 0.18)
	_draw_chevron(hero + Vector2(0, -14) + Vector2.from_angle(_heading) * (96.0 + sin(_time * 5.0) * 5.0), _heading, color)


func _draw_chevron(at: Vector2, angle: float, color: Color) -> void:
	var dir := Vector2.from_angle(angle)
	var side := dir.orthogonal()
	var shape := PackedVector2Array([at - dir * 12.0 + side * 17.0, at + dir * 13.0, at - dir * 12.0 - side * 17.0])
	_arrow.draw_polyline(shape, Color(UI.NIGHT, 0.55), 17.0, true)
	_arrow.draw_polyline(shape, color, 9.0, true)
	for point in shape:
		_arrow.draw_circle(point, 4.5, color, true, -1.0, true)


func _draw_exit_name(at: Vector2, text: String, screen: Rect2) -> void:
	var width := UI.FONT_BOLD.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 17).x
	var inset := UI.safe_insets(screen.size)
	var pos := Vector2(clampf(at.x - width * 0.5, maxf(12.0, inset.x), screen.size.x - width - maxf(12.0, inset.z)), clampf(at.y - 40.0, UI.hud_cover(screen.size).x + 26.0, screen.size.y - 20.0))
	if _zone_label.modulate.a > 0.0 and pos.y < _zone_label.get_rect().end.y + 20.0:
		return  # l'annonce du quartier passe d'abord
	_arrow.draw_style_box(UI.panel_style(0.75, 16), Rect2(pos + Vector2(-14, -23), Vector2(width + 28.0, 33)))
	_arrow.draw_string(UI.FONT_BOLD, pos, text, HORIZONTAL_ALIGNMENT_LEFT, -1, 17, UI.ACCENT_LIGHT)
