extends CanvasLayer
## Écran titre : ciel nocturne fendu, soleil fissuré, éclats qui tombent.
## Continuer / Nouvelle partie (confirmation si une sauvegarde existe) / Options / MAJ.

signal continue_pressed
signal new_game_pressed
signal options_pressed
signal update_pressed

const UI = preload("res://engine/ui/ui_theme.gd")

var root: Control
var _sky: Control
var _buttons: VBoxContainer
var _new_button: Button
var _update_button: Button
var _version: Label
var _title: Label
var _time := 0.0
var _confirm_until := 0
var _stars: Array = []


func _ready() -> void:
	layer = 50
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	_sky = Control.new()
	_sky.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_sky.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_sky.draw.connect(_draw_sky)
	root.add_child(_sky)
	var rng := RandomNumberGenerator.new()
	rng.seed = 42
	for i in 90:
		_stars.append(Vector3(rng.randf(), rng.randf() * 0.62, rng.randf() * TAU))
	var shards := CPUParticles2D.new()
	shards.amount = 26
	shards.lifetime = 7.0
	shards.preprocess = 7.0
	shards.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
	shards.emission_rect_extents = Vector2(700, 10)
	shards.position = Vector2(640, -20)
	shards.direction = Vector2(0.15, 1)
	shards.spread = 15.0
	shards.gravity = Vector2(0, 12)
	shards.initial_velocity_min = 30.0
	shards.initial_velocity_max = 70.0
	shards.angular_velocity_min = -90.0
	shards.angular_velocity_max = 90.0
	shards.scale_amount_min = 2.0
	shards.scale_amount_max = 5.0
	shards.color = Color(1.0, 0.8, 0.62, 0.75)
	root.add_child(shards)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 14)
	column.alignment = BoxContainer.ALIGNMENT_CENTER
	UI.place(column, Rect2(0.5, 0.0, 0.5, 1.0), Rect2(-330, 40, 330, -40))
	root.add_child(column)
	_title = UI.outlined(UI.label("Aube Fracturée", 74, UI.GOLD_LIGHT), 14)
	_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(_title)
	var subtitle := UI.outlined(UI.label(str(Content.config.get("chapter", "")), 24, UI.DAWN_PINK), 6)
	subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(subtitle)
	var gap := Control.new()
	gap.custom_minimum_size.y = 30
	column.add_child(gap)
	_buttons = VBoxContainer.new()
	_buttons.add_theme_constant_override("separation", 12)
	column.add_child(_buttons)
	_version = UI.label("", 16, UI.TEXT_DIM)
	UI.place(_version, Rect2(1, 1, 1, 1), Rect2(-260, -36, -16, -10))
	_version.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	root.add_child(_version)


func show_title(version_text: String) -> void:
	root.show()
	visible = true
	_version.text = version_text
	for child in _buttons.get_children():
		_buttons.remove_child(child)
		child.queue_free()
	var summary := Game.save_summary()
	if not summary.is_empty():
		var label := "Continuer   ·   Nv %d   ·   %s   ·   éclats %d/3" % [summary["level"], _time_text(int(summary["playtime"])), summary["shards"]]
		var cont := UI.button(label, Vector2(0, 64), 21)
		cont.pressed.connect(func() -> void:
			Audio.play_sfx("ui_confirm")
			continue_pressed.emit()
		)
		_buttons.add_child(cont)
	_new_button = UI.button("Nouvelle partie", Vector2(0, 64), 21)
	_new_button.pressed.connect(_on_new_game)
	_buttons.add_child(_new_button)
	var options := UI.button("Options", Vector2(0, 56), 19)
	options.pressed.connect(func() -> void: options_pressed.emit())
	_buttons.add_child(options)
	_update_button = UI.button("Mises à jour", Vector2(0, 56), 19)
	_update_button.pressed.connect(func() -> void: update_pressed.emit())
	_buttons.add_child(_update_button)
	for i in _buttons.get_child_count():
		var button: Control = _buttons.get_child(i)
		button.modulate.a = 0.0
		create_tween().tween_property(button, "modulate:a", 1.0, 0.35).set_delay(0.25 + i * 0.08)
	Audio.play_music("title", 1.2)
	await get_tree().process_frame
	(_buttons.get_child(0) as Button).grab_focus()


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
		_new_button.add_theme_color_override("font_color", UI.BAD)
		Audio.play_sfx("ui_error")
		return
	Audio.play_sfx("ui_confirm")
	new_game_pressed.emit()


func _process(delta: float) -> void:
	if not visible:
		return
	_time += delta
	_sky.queue_redraw()
	_title.position.y = sin(_time * 1.3) * 4.0
	if _confirm_until > 0 and Time.get_ticks_msec() > _confirm_until:
		_confirm_until = 0
		_new_button.text = "Nouvelle partie"
		_new_button.remove_theme_color_override("font_color")


func _draw_sky() -> void:
	var size := _sky.size
	var bands := [Color("#0a0c22"), Color("#1d1645"), Color("#4a2357"), Color("#a04a4f"), Color("#e8a25e")]
	var steps := 48
	for i in steps:
		var t := float(i) / steps
		var scaled := t * (bands.size() - 1)
		var index := mini(int(scaled), bands.size() - 2)
		var color: Color = bands[index].lerp(bands[index + 1], scaled - index)
		_sky.draw_rect(Rect2(0, size.y * 0.72 * t, size.x, size.y * 0.72 / steps + 1), color)
	for star in _stars:
		var alpha := 0.35 + 0.65 * absf(sin(_time * 1.5 + star.z))
		_sky.draw_rect(Rect2(star.x * size.x, star.y * size.y * 0.8, 2, 2), Color(1, 0.95, 0.85, alpha))
	var horizon := size.y * 0.72
	var sun := Vector2(size.x * 0.5, horizon + 10)
	_sky.draw_circle(sun, 120, Color(1.0, 0.72, 0.4, 0.25))
	_sky.draw_circle(sun, 86, Color(1.0, 0.84, 0.55, 0.95))
	var crack := PackedVector2Array([sun + Vector2(-20, -90), sun + Vector2(4, -52), sun + Vector2(-12, -20), sun + Vector2(14, 6)])
	_sky.draw_polyline(crack, Color("#2a1030"), 5.0)
	_sky.draw_polyline(crack, Color(1, 1, 1, 0.5 + 0.3 * sin(_time * 3.0)), 1.5)
	_sky.draw_rect(Rect2(0, horizon, size.x, size.y - horizon), Color("#141a3a"))
	for i in 14:
		var y := horizon + 8 + i * (size.y - horizon) / 14.0
		var width := 60.0 + 40.0 * sin(_time + i)
		_sky.draw_rect(Rect2(sun.x - width * (1.0 + i * 0.3) * 0.5 + sin(_time * 0.8 + i) * 10, y, width * (1.0 + i * 0.3), 2), Color(1, 0.8, 0.5, 0.35 - i * 0.02))


static func _time_text(seconds: int) -> String:
	return "%dh%02d" % [seconds / 3600, (seconds / 60) % 60]
