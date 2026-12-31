extends CanvasLayer
## Écran titre : Port-Brumaire sous la pluie, titre fendu en deux.
## Continuer / Nouvelle partie (confirmation si une sauvegarde existe) / Options / MAJ.
## Un bouton Quitter s'ajoute sur bureau ; le mobile se ferme par le système.

signal continue_pressed
signal new_game_pressed
signal options_pressed
signal update_pressed
signal quit_pressed

const UI = preload("res://engine/ui/ui_theme.gd")
const World = preload("res://engine/world/world.gd")
const SaveStore = preload("res://engine/core/save_store.gd")
const BACKGROUND := preload("res://assets/title_bg.png")
const FOREGROUND := preload("res://assets/title_fg.png")
const TITLE := ["AUBE", "FRACTURÉE"]

var root: Control
var _background: TextureRect
var _foreground: TextureRect
var _rain: CPUParticles2D
var _logo: Control
var _logo_size := 80
var _tagline: Label
var _buttons: VBoxContainer
var _new_button: Button
var _update_button: Button
var _version: Label
var _time := 0.0
var _confirm_until := 0


func _ready() -> void:
	layer = 50
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	root.resized.connect(_layout)
	_background = _picture(BACKGROUND)
	_rain = CPUParticles2D.new()
	_rain.texture = World.rain_texture()
	_rain.amount = 140
	_rain.preprocess = 1.0
	_rain.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	_rain.direction = Vector2(-0.2, 1)
	_rain.spread = 2.0
	_rain.gravity = Vector2.ZERO
	_rain.initial_velocity_min = 900.0
	_rain.initial_velocity_max = 1200.0
	_rain.scale_amount_min = 2.0
	_rain.scale_amount_max = 3.0
	_rain.color = Color(0.7, 0.85, 1.0, 0.35)
	root.add_child(_rain)
	_foreground = _picture(FOREGROUND)
	# Le titre est dessiné en deux moitiés découpées : la cassure les décale.
	_logo = Control.new()
	_logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_logo)
	for i in 2:
		var half := Control.new()
		half.clip_contents = true
		half.mouse_filter = Control.MOUSE_FILTER_IGNORE
		half.draw.connect(_draw_logo.bind(half, i))
		_logo.add_child(half)
	_tagline = UI.outlined(UI.label(str(Content.config.get("tagline", "")), 20, UI.GOLD_LIGHT), 6)
	root.add_child(_tagline)
	_buttons = VBoxContainer.new()
	_buttons.alignment = BoxContainer.ALIGNMENT_END
	_buttons.add_theme_constant_override("separation", 8)
	root.add_child(_buttons)
	_version = UI.outlined(UI.label("", 14, UI.TEXT_DIM), 4)
	_version.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(_version)
	_layout()


func _picture(texture: Texture2D) -> TextureRect:
	var picture := TextureRect.new()
	picture.texture = texture
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(picture)
	return picture


func _layout() -> void:
	if root == null or _version == null:
		return
	var size := root.get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var portrait := UI.portrait(size)
	var margin := 24.0 if portrait or UI.compact(size) else 64.0
	var left := maxf(margin, insets.x)
	var top := maxf(margin, insets.y)
	var right := size.x - maxf(margin, insets.z)
	var bottom := size.y - maxf(20.0, insets.w)
	# L'image carrée couvre l'écran, avec une marge pour que le premier plan glisse sans découvrir
	# le bord ; sur un écran très large, le quai sous le vélo (ligne 376) reste visible.
	var zoom := maxf(size.x, size.y) * 1.03 / BACKGROUND.get_width()
	for picture: TextureRect in [_background, _foreground]:
		picture.size = BACKGROUND.get_size() * zoom
		picture.position = Vector2((size.x - picture.size.x) * 0.5, minf(size.y - 376.0 * zoom, (size.y - picture.size.y) * 0.5))
	_rain.position = Vector2(size.x * 0.6, -20.0)
	_rain.emission_rect_extents = Vector2(size.x * 0.7, 10.0)
	_rain.lifetime = size.y / 900.0
	_logo_size = int(minf(size.x * 0.155, size.y * 0.2) if portrait else minf(size.y * 0.15, 104.0))
	var width := UI.FONT_BOLD.get_string_size(TITLE[1], HORIZONTAL_ALIGNMENT_LEFT, -1, _logo_size).x
	_logo.position = Vector2((size.x - width) * 0.5 if portrait else left, top + (size.y * 0.05 if portrait else 0.0))
	var line := _logo_size * 0.98
	for i in 2:
		# La cassure traverse « FRACTURÉE » aux deux tiers.
		var half: Control = _logo.get_child(i)
		half.position = Vector2(-20, 0 if i == 0 else line * 1.56)
		half.size = Vector2(width + 60.0, line * 1.56 if i == 0 else line)
	_tagline.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER if portrait else HORIZONTAL_ALIGNMENT_LEFT
	UI.place(_tagline, Rect2(0, 0, 0, 0), Rect2(left, _logo.position.y + line * 2.2 + 6.0, right, _logo.position.y + line * 2.2 + 36.0))
	var column := minf(400.0, right - left)
	var from := (size.x - column) * 0.5 if portrait else left
	UI.place(_buttons, Rect2(0, 0, 0, 0), Rect2(from, bottom - 380.0, from + column, bottom - (26.0 if portrait else 0.0)))
	UI.place(_version, Rect2(0, 0, 0, 0), Rect2(left, bottom - 18.0, right, bottom))


func show_title(version_text: String) -> void:
	root.show()
	visible = true
	_version.text = version_text
	_buttons.show()
	for child in _buttons.get_children():
		_buttons.remove_child(child)
		child.queue_free()
	var summary := Game.save_summary()
	if not summary.is_empty():
		var cont := UI.card_button("Continuer", "Nv %d  ·  %s  ·  %s" % [summary["level"], summary["place"], _time_text(int(summary["playtime"]))])
		cont.pressed.connect(_start.bind(continue_pressed))
		_buttons.add_child(cont)
	elif FileAccess.file_exists(SaveStore.archive_path(Game.save_path)):
		var note := UI.outlined(UI.label("Nouvelle histoire, nouveau monde : ta partie sur l'ancienne île est gardée à part.", 16, UI.TEXT), 5)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_buttons.add_child(note)
	_new_button = UI.button("Nouvelle partie", Vector2(0, 56), 20)
	_new_button.pressed.connect(_on_new_game)
	_buttons.add_child(_new_button)
	var options := UI.button("Options", Vector2(0, 54))
	options.pressed.connect(func() -> void: options_pressed.emit())
	_buttons.add_child(options)
	_update_button = UI.button("Mises à jour", Vector2(0, 54))
	_update_button.pressed.connect(func() -> void: update_pressed.emit())
	_buttons.add_child(_update_button)
	if UI.shows_quit_button(Controls.is_mobile()):
		var quit := UI.button("Quitter", Vector2(0, 54))
		quit.pressed.connect(func() -> void:
			Audio.play_sfx("ui_confirm")
			quit_pressed.emit()
		)
		_buttons.add_child(quit)
	_layout()
	for i in _buttons.get_child_count():
		var button: Control = _buttons.get_child(i)
		button.modulate.a = 0.0
		create_tween().tween_property(button, "modulate:a", 1.0, 0.35).set_delay(0.25 + i * 0.08)
	Audio.play_music("title", 1.2)
	Audio.play_ambience("waves_loop")
	Audio.play_rain(true)
	await get_tree().process_frame
	for child in _buttons.get_children():
		if child is Button:
			child.grab_focus()
			break


func hide_title() -> void:
	root.hide()
	visible = false


func set_update_badge(text: String) -> void:
	if _update_button != null and is_instance_valid(_update_button):
		_update_button.text = "Mises à jour · %s" % text


func _on_new_game() -> void:
	if Game.has_save() and Time.get_ticks_msec() > _confirm_until:
		# Écraser une sauvegarde demande une seconde pression (perte de données).
		_confirm_until = Time.get_ticks_msec() + 4000
		_new_button.text = "Écraser la sauvegarde ? Appuie encore"
		_new_button.add_theme_font_size_override("font_size", 17)
		_new_button.add_theme_color_override("font_color", UI.BAD)
		Audio.play_sfx("ui_error")
		return
	_start(new_game_pressed)


## Les boutons disparaissent dès le choix : une seconde pression pendant le fondu lancerait deux parties.
func _start(chosen: Signal) -> void:
	Audio.play_sfx("ui_confirm")
	_buttons.hide()
	chosen.emit()


func _process(delta: float) -> void:
	if not visible:
		return
	_time += delta
	_foreground.position.x = _background.position.x + sin(_time * 0.35) * 4.0
	for half: Control in _logo.get_children():
		half.queue_redraw()
	if _confirm_until > 0 and Time.get_ticks_msec() > _confirm_until:
		_confirm_until = 0
		_new_button.text = "Nouvelle partie"
		_new_button.add_theme_font_size_override("font_size", 20)
		_new_button.remove_theme_color_override("font_color")


## Une moitié du titre : aberration chromatique, et un sursaut toutes les cinq secondes.
func _draw_logo(half: Control, index: int) -> void:
	var glitch := fmod(_time, 5.0) < 0.14
	var shift := (-3.0 if index == 0 else 4.0) + (randf_range(-10.0, 10.0) if glitch else 0.0)
	var split := 7.0 if glitch else 2.5
	for i in TITLE.size():
		var at := Vector2(20.0 + shift, _logo_size * (0.98 * i + 0.86)) - Vector2(0, half.position.y)
		half.draw_string_outline(UI.FONT_BOLD, at, TITLE[i], HORIZONTAL_ALIGNMENT_LEFT, -1, _logo_size, 18, Color(UI.NIGHT, 0.75))
		half.draw_string(UI.FONT_BOLD, at + Vector2(-split, 0), TITLE[i], HORIZONTAL_ALIGNMENT_LEFT, -1, _logo_size, Color(UI.HOT, 0.85))
		half.draw_string(UI.FONT_BOLD, at + Vector2(split, 0), TITLE[i], HORIZONTAL_ALIGNMENT_LEFT, -1, _logo_size, Color(UI.ACCENT, 0.85))
		half.draw_string(UI.FONT_BOLD, at, TITLE[i], HORIZONTAL_ALIGNMENT_LEFT, -1, _logo_size, Color.WHITE)


static func _time_text(seconds: int) -> String:
	return "%dh%02d" % [seconds / 3600, (seconds / 60) % 60]
