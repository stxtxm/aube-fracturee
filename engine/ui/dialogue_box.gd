extends CanvasLayer
## Boîte de dialogue : texte qui s'écrit lettre à lettre avec « voix » (blips), grand
## portrait expressif derrière le panneau, nom, choix. Un récit sur une image plein écran
## s'écrit sans panneau, comme un sous-titre. A / toucher = avancer (complète d'abord le
## texte), B maintenu = défilement rapide.
##   await dialogue.say("Bonjour", {"name": "Orso", "portrait": "orso", "expr": "happy", "pitch": 0.8})
##   var index: int = await dialogue.choose(["Oui", "Non"], "Tu viens ?", speaker)

signal _advanced
signal _chosen(index: int)

const UI = preload("res://engine/ui/ui_theme.gd")
const PORTRAIT_PATH := "res://assets/portraits/%s.webp"
const PORTRAIT_SIZE := Vector2(480, 502)
const EXPRESSIONS := {"neutral": 0, "happy": 1, "worried": 2, "surprised": 2, "sad": 2}
const CHARS_PER_SECOND := 46.0
const LAYER := 40

var root: Control
var panel: PanelContainer
var text_label: RichTextLabel
var name_label: Label
var portrait: TextureRect
var next_icon: Control
var _choices_scroll: ScrollContainer
var choices: VBoxContainer

## Tests : les répliques passent seules et les choix prennent `auto_choice`.
var auto := false
var auto_choice := 0
## Journal des répliques affichées (utile aux tests et au débogage).
var history: Array = []

var _open := false
var _typing := false
var _visible := 0.0
var _pitch := 1.0
var _last_blip := 0
var _shown_at := 0
var _choosing := false
var _waiting := false
## Récit sur une image : des sous-titres centrés, plus grands et sans panneau.
var _caption := false
var _tween: Tween
var _portrait_tween: Tween
var _portrait_id := ""
var _time := 0.0


func _ready() -> void:
	layer = LAYER
	process_mode = Node.PROCESS_MODE_ALWAYS
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	portrait = TextureRect.new()
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT
	portrait.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(portrait)
	panel = PanelContainer.new()
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(panel)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 4)
	panel.add_child(column)
	name_label = UI.title("", 18, UI.ACCENT)
	column.add_child(name_label)
	text_label = RichTextLabel.new()
	text_label.bbcode_enabled = true
	text_label.fit_content = false
	text_label.scroll_active = false
	text_label.size_flags_vertical = Control.SIZE_EXPAND_FILL
	text_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	column.add_child(text_label)
	next_icon = Control.new()
	next_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	next_icon.draw.connect(func() -> void:
		next_icon.draw_polyline(PackedVector2Array([Vector2(-9, -4), Vector2(0, 5), Vector2(9, -4)]), UI.ACCENT, 4.0, true)
	)
	root.add_child(next_icon)
	_choices_scroll = ScrollContainer.new()
	_choices_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_choices_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	root.add_child(_choices_scroll)
	choices = VBoxContainer.new()
	choices.add_theme_constant_override("separation", 10)
	choices.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	choices.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_choices_scroll.add_child(choices)
	_hide_now()
	_layout()


func _layout() -> void:
	if choices == null:
		return
	var size := root.get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var available := maxf(size.x - maxf(16.0, insets.x) - maxf(16.0, insets.z), 220.0)
	var bottom := maxf(20.0, insets.w)
	var compact := UI.portrait(size) or UI.compact(size)
	var width := minf(1000.0, available)
	var height := 176.0 if UI.portrait(size) else (132.0 if compact else 148.0)  # trois lignes debout, deux couché
	UI.place(panel, Rect2(0.5, 1.0, 0.5, 1.0), Rect2(-width * 0.5, -bottom - height, width * 0.5, -bottom))
	var tall := minf(size.y * 0.46, 330.0)
	portrait.size = PORTRAIT_SIZE * tall / PORTRAIT_SIZE.y
	portrait.position.x = panel.position.x + 8.0
	for weight in ["normal", "bold"]:
		text_label.add_theme_font_size_override("%s_font_size" % weight, (20 if compact else 23) + (5 if _caption else 0))
	text_label.add_theme_constant_override("line_separation", 3 if compact else 5)
	_place_choices()


## Choix empilés au-dessus de la boîte, à côté du portrait quand la place le permet ; ils
## défilent s'ils dépassent l'écran.
func _place_choices() -> void:
	var size := root.get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var room := size.y + panel.offset_top - maxf(16.0, insets.y) - 18.0
	var height := minf(choices.get_combined_minimum_size().y, room)
	var left := panel.offset_left
	var base := size.y + panel.offset_top + 4.0
	if panel.offset_right - left - portrait.size.x >= 380.0:
		left = maxf(left + portrait.size.x, panel.offset_right - 620.0)
	elif _choosing:
		base -= height + 24.0
	UI.place(_choices_scroll, Rect2(0.5, 1.0, 0.5, 1.0), Rect2(left, panel.offset_top - 18.0 - height, panel.offset_right, panel.offset_top - 18.0))
	portrait.position.y = base - portrait.size.y  # le buste se tient sur le panneau, ou sur les choix d'un téléphone debout


func is_open() -> bool:
	return _open


func say(text: String, speaker: Dictionary = {}) -> void:
	history.append(text)
	if auto:
		await get_tree().process_frame
		return
	await _show(text, speaker)
	_waiting = true
	await _advanced
	_waiting = false


func choose(labels: Array, text: String = "", speaker: Dictionary = {}) -> int:
	if auto:
		history.append(text)
		await get_tree().process_frame
		return clampi(auto_choice, 0, labels.size() - 1)
	if not text.is_empty() or not _open:
		await _show(text, speaker)
		while _typing:
			await get_tree().process_frame
	_choosing = true
	next_icon.visible = false
	for child in choices.get_children():
		choices.remove_child(child)
		child.queue_free()
	for i in labels.size():
		var button := UI.button(str(labels[i]), Vector2(0, 56), 19)
		button.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		button.add_theme_stylebox_override("normal", UI.panel_style(0.95, 16))
		button.pressed.connect(func() -> void: _chosen.emit(i))
		button.focus_entered.connect(func() -> void: Audio.play_sfx("ui_move", 1.0, -8.0))
		choices.add_child(button)
		button.modulate.a = 0.0
		create_tween().tween_property(button, "modulate:a", 1.0, 0.15).set_delay(i * 0.05)
	choices.show()
	_place_choices()
	await get_tree().process_frame
	# La hauteur d'un libellé sur plusieurs lignes n'est connue qu'une fois sa largeur fixée.
	_place_choices()
	if choices.get_child_count() > 0:
		(choices.get_child(0) as Button).grab_focus()
	var index: int = await _chosen
	Audio.play_sfx("ui_confirm")
	Controls.vibrate("light")
	_choosing = false
	choices.hide()
	for child in choices.get_children():
		child.queue_free()
	_place_choices()
	return index


func close() -> void:
	if not _open:
		return
	_open = false
	_typing = false
	if _tween != null and _tween.is_valid():
		_tween.kill()
	next_icon.hide()
	_tween = create_tween().set_parallel()
	_tween.tween_property(portrait, "modulate:a", 0.0, 0.14)
	_tween.tween_property(panel, "modulate:a", 0.0, 0.14)
	_tween.tween_property(panel, "scale", Vector2(1.0, 0.7), 0.14)
	await _tween.finished
	if not _open:
		_hide_now()


func _show(text: String, speaker: Dictionary) -> void:
	var who := str(speaker.get("name", ""))
	name_label.text = who
	name_label.visible = not who.is_empty()
	_pitch = float(speaker.get("pitch", 1.0))
	_show_portrait(str(speaker.get("portrait", "")), str(speaker.get("expr", "neutral")))
	_caption = who.is_empty() and Screen.picture_shown()
	_layout()
	var bare := StyleBoxEmpty.new()
	bare.content_margin_bottom = 16.0  # la flèche se place sous la légende, pas dessus
	panel.add_theme_stylebox_override("panel", bare if _caption else UI.panel_style(0.95, 24))
	text_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER if _caption else HORIZONTAL_ALIGNMENT_LEFT
	text_label.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM if _caption else (VERTICAL_ALIGNMENT_CENTER if who.is_empty() else VERTICAL_ALIGNMENT_TOP)
	text_label.text = text
	text_label.visible_characters = 0
	_visible = 0.0
	_last_blip = 0
	_typing = true
	_shown_at = Time.get_ticks_msec()
	next_icon.visible = false
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	if not _open:
		_open = true
		# Une voix dans le noir (ou dans le blanc) reste lisible par-dessus le fondu.
		layer = Screen.layer + 1 if Screen.fade_alpha() > 0.0 else LAYER
		panel.show()
		if _tween != null and _tween.is_valid():
			_tween.kill()
		panel.pivot_offset = Vector2(panel.size.x * 0.5, panel.size.y)
		panel.modulate.a = 0.0
		panel.scale = Vector2(0.96, 0.6)
		_tween = create_tween().set_parallel().set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
		_tween.tween_property(panel, "modulate:a", 1.0, 0.16)
		_tween.tween_property(panel, "scale", Vector2.ONE, 0.24)
		Audio.play_sfx("ui_open", 1.0, -8.0)
	if text.is_empty():
		_typing = false


func _process(delta: float) -> void:
	_time += delta
	if not _open:
		return
	if _typing:
		var total := text_label.get_total_character_count()
		var speed := CHARS_PER_SECOND * (3.0 if Input.is_action_pressed("cancel") else 1.0)
		_visible = minf(_visible + delta * speed, float(total))
		text_label.visible_characters = int(_visible)
		if int(_visible) - _last_blip >= 2:
			_last_blip = int(_visible)
			var ch := text_label.get_parsed_text().substr(maxi(_last_blip - 1, 0), 1)
			if ch.strip_edges() != "":
				Audio.play_sfx("text_blip", _pitch * randf_range(0.94, 1.06), -12.0)
		if int(_visible) >= total:
			_typing = false
	var rect := panel.get_global_rect()
	next_icon.visible = _waiting and not _typing
	if next_icon.visible:
		var spot := Vector2(rect.get_center().x, rect.end.y - 2.0) if _caption else rect.end - Vector2(34, 26)
		next_icon.position = spot + Vector2(0, sin(_time * 6.0) * 3.0)


func _unhandled_input(event: InputEvent) -> void:
	if not _waiting and not _typing:
		return
	var pressed := event.is_action_pressed("accept")
	if event is InputEventScreenTouch and event.pressed:
		pressed = true
	elif event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_LEFT and event.device != InputEvent.DEVICE_ID_EMULATION:
		pressed = true
	if not pressed:
		return
	get_viewport().set_input_as_handled()
	if Time.get_ticks_msec() - _shown_at < 120:
		return
	if _typing:
		_visible = float(text_label.get_total_character_count())
		text_label.visible_characters = -1
		_typing = false
	else:
		Audio.play_sfx("ui_move", 1.2, -10.0)
		_advanced.emit()


func _input(event: InputEvent) -> void:
	# B pendant un choix vise la dernière option (« Non », « Plus tard »…) sans la valider :
	# à force de presser B pour accélérer le texte, on ne choisit pas une fin par accident.
	if _choosing and event.is_action_pressed("cancel") and choices.get_child_count() > 0:
		get_viewport().set_input_as_handled()
		(choices.get_child(-1) as Button).grab_focus()


## Montre l'interlocuteur ; un nouveau visage entre en glissant.
func _show_portrait(id: String, expr: String) -> void:
	var path := PORTRAIT_PATH % id
	portrait.visible = not id.is_empty() and ResourceLoader.exists(path)
	if not portrait.visible:
		_portrait_id = ""
		return
	var face := AtlasTexture.new()
	face.atlas = load(path)
	face.region = Rect2(Vector2(PORTRAIT_SIZE.x * int(EXPRESSIONS.get(expr, 0)), 0), PORTRAIT_SIZE)
	portrait.texture = face
	if id == _portrait_id:
		return
	_portrait_id = id
	if _portrait_tween != null and _portrait_tween.is_valid():
		_portrait_tween.kill()
	_portrait_tween = create_tween().set_parallel().set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	var home := panel.position.x + 8.0
	_portrait_tween.tween_property(portrait, "position:x", home, 0.3).from(home - 36.0)
	_portrait_tween.tween_property(portrait, "modulate:a", 1.0, 0.22).from(0.0)


func _hide_now() -> void:
	panel.hide()
	portrait.hide()
	_portrait_id = ""
	choices.hide()
	next_icon.hide()
	panel.modulate.a = 1.0
	panel.scale = Vector2.ONE
