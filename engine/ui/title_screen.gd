extends CanvasLayer
## Écran titre : la baie de Port-Brumaire, le soleil captif au sommet de la Tour Phare et
## Kael qui la regarde. Continuer / Nouvelle partie (confirmation si une sauvegarde existe) /
## Options / MAJ. Un bouton Quitter s'ajoute sur bureau ; le mobile se ferme par le système.

signal continue_pressed
signal new_game_pressed
signal options_pressed
signal update_pressed
signal quit_pressed

const UI = preload("res://engine/ui/ui_theme.gd")
const Prop = preload("res://engine/world/prop.gd")
const World = preload("res://engine/world/world.gd")
const SaveStore = preload("res://engine/core/save_store.gd")
const BACKGROUND := preload("res://assets/pictures/title.webp")
const HERO := preload("res://assets/pictures/title_hero.webp")
const LOGO := preload("res://assets/pictures/logo.webp")
## Centre du soleil dans l'image, en parts de sa taille (tools/art/scenes.py › title).
const SUN := Vector2(0.5, 0.27)

var root: Control
var _background: TextureRect
var _hero: TextureRect
var _sun: TextureRect
var _rain: CPUParticles2D
var _shade: TextureRect
var _logo: TextureRect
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
	_sun = _picture(Prop.disc())
	_sun.material = CanvasItemMaterial.new()
	(_sun.material as CanvasItemMaterial).blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
	_rain = CPUParticles2D.new()
	_rain.texture = World.rain_texture()
	_rain.particle_flag_align_y = true
	_rain.amount = 90
	_rain.preprocess = 1.0
	_rain.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	_rain.direction = Vector2(-0.2, 1)
	_rain.spread = 2.0
	_rain.gravity = Vector2.ZERO
	_rain.initial_velocity_min = 900.0
	_rain.initial_velocity_max = 1200.0
	_rain.scale_amount_min = 0.5
	_rain.scale_amount_max = 0.9
	_rain.color = Color(0.75, 0.86, 1.0, 0.28)
	root.add_child(_rain)
	_hero = _picture(HERO)
	_shade = UI.shade(Vector2.ZERO, Vector2.ONE)
	root.add_child(_shade)
	_logo = _picture(LOGO)
	_tagline = UI.outlined(UI.label(str(Content.config.get("tagline", "")), 19, UI.TEXT), 7)
	_tagline.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	root.add_child(_tagline)
	_buttons = VBoxContainer.new()
	_buttons.alignment = BoxContainer.ALIGNMENT_END
	_buttons.add_theme_constant_override("separation", 10)
	root.add_child(_buttons)
	_version = UI.outlined(UI.label("", 14, UI.TEXT_DIM), 4)
	_version.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(_version)
	_layout()


func _picture(texture: Texture2D) -> TextureRect:
	var picture := TextureRect.new()
	picture.texture = texture
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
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
	# L'image carrée couvre l'écran ; en paysage la scène glisse à droite, à côté du menu.
	var side := maxf(size.x * (1.0 if portrait else 1.12), size.y) * 1.03
	_background.size = Vector2(side, side)
	_background.position = Vector2((size.x - side) * (0.5 if portrait else 0.0), (size.y - side) * (0.5 if portrait else 0.36))
	_hero.size = _background.size
	_sun.size = Vector2.ONE * side * 0.62
	# Un voile derrière le menu : à gauche couché, en bas debout.
	_shade.size = Vector2(size.x, size.y * 0.5) if portrait else Vector2(size.x * 0.56, size.y)
	_shade.position = Vector2(0, size.y * 0.5) if portrait else Vector2.ZERO
	(_shade.texture as GradientTexture2D).fill_from = Vector2(0, 1) if portrait else Vector2.ZERO
	(_shade.texture as GradientTexture2D).fill_to = Vector2.ZERO if portrait else Vector2(1, 0)
	_rain.position = Vector2(size.x * 0.6, -40.0)
	_rain.emission_rect_extents = Vector2(size.x * 0.7, 10.0)
	_rain.lifetime = size.y / 850.0
	var width := minf(size.x - margin * 2.0, size.y * 0.62 if portrait else minf(size.x * 0.42, size.y * 0.78))
	_logo.size = Vector2(width, width * LOGO.get_height() / LOGO.get_width())
	_logo.position = Vector2((size.x - width) * 0.5 if portrait else left, top)
	_tagline.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER if portrait else HORIZONTAL_ALIGNMENT_LEFT
	_tagline.visible = portrait or not UI.compact(size)  # un téléphone couché n'a de place que pour le menu
	var line := _logo.position.y + _logo.size.y + 14.0
	UI.place(_tagline, Rect2(0, 0, 0, 0), Rect2(left, line, right if portrait else left + maxf(width, 420.0), line + 30.0))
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
		UI.feature(cont)
		cont.pressed.connect(_start.bind(continue_pressed))
		_buttons.add_child(cont)
	elif SaveStore.has_archive(Game.save_path):
		var note := UI.outlined(UI.label("L'histoire a changé : ton ancienne partie est gardée à part.", 16, UI.TEXT), 5)
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_buttons.add_child(note)
	_new_button = UI.button("Nouvelle partie", Vector2(0, 56), 20)
	if summary.is_empty():
		UI.feature(_new_button)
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
	# Le premier plan glisse à peine devant la ville, et le soleil captif respire.
	_hero.position = _background.position + Vector2(sin(_time * 0.3) * 5.0, 0)
	_sun.position = _background.position + _background.size * SUN - _sun.size * 0.5
	_sun.modulate = Color(1.0, 0.62, 0.24, 0.16 + 0.05 * sin(_time * 1.3))
	if _confirm_until > 0 and Time.get_ticks_msec() > _confirm_until:
		_confirm_until = 0
		_new_button.text = "Nouvelle partie"
		_new_button.add_theme_font_size_override("font_size", 20)
		_new_button.remove_theme_color_override("font_color")


static func _time_text(seconds: int) -> String:
	return "%dh%02d" % [seconds / 3600, (seconds / 60) % 60]
