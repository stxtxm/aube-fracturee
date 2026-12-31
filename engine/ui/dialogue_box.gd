extends CanvasLayer
## Boîte de dialogue : texte qui s'écrit lettre à lettre avec « voix » (blips),
## portrait expressif, plaque de nom, choix. A / toucher = avancer (complète
## d'abord le texte), B maintenu = défilement rapide.
##   await dialogue.say("Bonjour", {"name": "Orso", "portrait": "orso", "expr": "happy", "pitch": 0.8})
##   var index: int = await dialogue.choose(["Oui", "Non"], "Tu viens ?", speaker)

signal _advanced
signal _chosen(index: int)

const UI = preload("res://engine/ui/ui_theme.gd")
const PORTRAIT_PATH := "res://assets/portraits/%s.png"
const EXPRESSIONS := {"neutral": 0, "happy": 1, "worried": 2, "surprised": 2, "sad": 2}
const CHARS_PER_SECOND := 46.0
const LAYER := 40

var root: Control
var panel: PanelContainer
var text_label: RichTextLabel
var name_plate: PanelContainer
var name_label: Label
var portrait: TextureRect
var next_icon: Label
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
var _tween: Tween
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
	panel = PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 18, 2, 0.96))
	panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(panel)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 16)
	panel.add_child(row)
	portrait = TextureRect.new()
	portrait.custom_minimum_size = Vector2(136, 136)
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	portrait.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	row.add_child(portrait)
	text_label = RichTextLabel.new()
	text_label.bbcode_enabled = true
	text_label.fit_content = false
	text_label.scroll_active = false
	text_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	text_label.size_flags_vertical = Control.SIZE_EXPAND_FILL
	text_label.add_theme_font_size_override("normal_font_size", 25)
	text_label.add_theme_font_size_override("bold_font_size", 25)
	text_label.add_theme_constant_override("line_separation", 6)
	text_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(text_label)
	name_plate = PanelContainer.new()
	var plate_style := UI.panel_style(UI.NIGHT, UI.HOT, 8, 2, 1.0)
	plate_style.content_margin_top = 4
	plate_style.content_margin_bottom = 4
	name_plate.add_theme_stylebox_override("panel", plate_style)
	root.add_child(name_plate)
	name_label = UI.title("", 19, UI.TEXT)
	name_plate.add_child(name_label)
	next_icon = UI.label("▼", 20, UI.ACCENT)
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
	if root == null or panel == null or choices == null or _choices_scroll == null or portrait == null or text_label == null:
		return
	var size := root.get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var left := maxf(16.0, insets.x)
	var right := maxf(16.0, insets.z)
	var bottom := maxf(20.0, insets.w)
	var available := maxf(size.x - left - right, 220.0)
	var compact := UI.portrait(size) or UI.compact(size)
	var width := minf(1080.0, available)
	var height := minf(230.0 if UI.portrait(size) else 190.0, maxf(size.y * 0.38, 120.0))
	UI.place(panel, Rect2(0.5, 1.0, 0.5, 1.0), Rect2(-width * 0.5, -bottom - height, width * 0.5, -bottom))
	var portrait_size := minf(144.0, minf(width * 0.24, height - 24.0))
	portrait.custom_minimum_size = Vector2(portrait_size, portrait_size)
	text_label.add_theme_font_size_override("normal_font_size", 20 if compact else 23)
	text_label.add_theme_font_size_override("bold_font_size", 20 if compact else 23)
	text_label.add_theme_constant_override("line_separation", 2 if compact else 5)
	_place_choices()


## Choix empilés au-dessus de la boîte ; ils défilent s'ils dépassent l'écran.
func _place_choices() -> void:
	var size := root.get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var room := size.y + panel.offset_top - maxf(16.0, insets.y) - 34.0
	var height := minf(choices.get_combined_minimum_size().y, room)
	var half := minf(620.0, size.x - 32.0) * 0.5
	UI.place(_choices_scroll, Rect2(0.5, 1.0, 0.5, 1.0), Rect2(-half, panel.offset_top - 34.0 - height, half, panel.offset_top - 34.0))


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
	return index


func close() -> void:
	if not _open:
		return
	_open = false
	_typing = false
	if _tween != null and _tween.is_valid():
		_tween.kill()
	name_plate.hide()
	next_icon.hide()
	_tween = create_tween().set_parallel()
	_tween.tween_property(panel, "modulate:a", 0.0, 0.14)
	_tween.tween_property(panel, "scale", Vector2(1.0, 0.7), 0.14)
	await _tween.finished
	if not _open:
		_hide_now()


func _show(text: String, speaker: Dictionary) -> void:
	var who := str(speaker.get("name", ""))
	name_label.text = who
	name_plate.reset_size()
	name_plate.visible = not who.is_empty()
	_pitch = float(speaker.get("pitch", 1.0))
	portrait.texture = _portrait(str(speaker.get("portrait", "")), str(speaker.get("expr", "neutral")))
	portrait.visible = portrait.texture != null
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
	name_plate.position = rect.position + Vector2(28, -name_plate.size.y + 8)
	next_icon.visible = _waiting and not _typing
	if next_icon.visible:
		next_icon.position = Vector2(rect.end.x - 40, rect.end.y - 38 + sin(_time * 6.0) * 3.0)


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


func _portrait(id: String, expr: String) -> Texture2D:
	var path := PORTRAIT_PATH % id
	if id.is_empty() or not ResourceLoader.exists(path):
		return null
	var atlas := AtlasTexture.new()
	atlas.atlas = load(path)
	atlas.region = Rect2(64 * int(EXPRESSIONS.get(expr, 0)), 0, 64, 64)
	return atlas


func _hide_now() -> void:
	panel.hide()
	name_plate.hide()
	choices.hide()
	next_icon.hide()
	panel.modulate.a = 1.0
	panel.scale = Vector2.ONE
