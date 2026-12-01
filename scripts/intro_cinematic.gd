extends Control

# Cinématique d'introduction : première bataille de Kael, défaite face au dragon,
# puis réveil sur un continent inconnu.

signal finished

const UI = preload("res://scripts/ui_theme.gd")

const HERO_TEX: Texture2D = preload("res://assets/hero_overworld.png")
const MEADOW_BG: Texture2D = preload("res://assets/battle_bg_meadow.png")
const FOREST_BG: Texture2D = preload("res://assets/battle_bg_forest.png")
const SHORE_BG: Texture2D = preload("res://assets/battle_bg_shore.png")

enum Beat {
	FADE_IN,
	TITLE,
	BATTLEFIELD,
	DRAGON_APPEAR,
	DRAGON_ROAR,
	PARTNERS_FALL,
	KAEL_STANDS,
	DRAGON_BLAST,
	KAEL_FALLS,
	BLACKOUT,
	WAKE_SHORE,
	LOOK_AROUND,
	RESOLVE,
	FADE_OUT,
	DONE,
}

const INTRO_TITLE := "Aube Fracturée"
const INTRO_SUBTITLE := "Prologue"

var _beat: int = Beat.FADE_IN
var _time := 0.0
var _beat_time := 0.0
var _fade := 1.0
var _fade_target := 0.0
var _fade_speed := 1.4
var _dialogue_index := 0
var _dialogue_char := 0.0
var _dialogue_done := false
var _awaiting_advance := false
var _auto_advance_timer := 0.0
var _shake := 0.0
var _flash := 0.0
var _flash_color := Color.WHITE
var _transitioning := false
var _skip_hint_alpha := 0.0

# Visual state
var _dragon_x := 1.25
var _dragon_y := 0.18
var _dragon_scale := 0.75
var _dragon_alpha := 0.0
var _dragon_fire := 0.0
var _hero_x := 0.32
var _hero_y := 0.60
var _hero_alpha := 1.0
var _hero_fallen := 0.0
var _hero_stagger := 0.0
var _partner_states: Array[Dictionary] = []
var _smoke_particles: Array[Dictionary] = []
var _embers: Array[Dictionary] = []
var _rain_drops: Array[Dictionary] = []
var _shore_mist := 0.0
var _camera_pan := 0.0
var _sky_tint := Color(1, 1, 1, 1)
var _vignette := 0.35

# UI
var _dialogue_panel: PanelContainer
var _speaker_label: Label
var _dialogue_label: Label
var _continue_label: Label
var _title_label: Label
var _subtitle_label: Label
var _skip_label: Label

var _beats: Array[Dictionary] = []


func _ready() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_ALL
	theme = UI.build()
	_build_ui()
	_build_beats()
	_init_visuals()
	_apply_beat()
	grab_focus()


func _build_ui() -> void:
	# Dialogue panel
	_dialogue_panel = PanelContainer.new()
	_dialogue_panel.anchor_left = 0.08
	_dialogue_panel.anchor_right = 0.92
	_dialogue_panel.anchor_top = 0.72
	_dialogue_panel.anchor_bottom = 0.95
	_dialogue_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_dialogue_panel.visible = false
	var panel_style := UI.panel_style(Color(0.97, 0.94, 0.86, 0.96), UI.BORDER, 14, 3)
	panel_style.content_margin_left = 28
	panel_style.content_margin_right = 28
	panel_style.content_margin_top = 18
	panel_style.content_margin_bottom = 16
	_dialogue_panel.add_theme_stylebox_override("panel", panel_style)
	add_child(_dialogue_panel)

	var vbox := VBoxContainer.new()
	vbox.add_theme_constant_override("separation", 6)
	_dialogue_panel.add_child(vbox)

	_speaker_label = Label.new()
	_speaker_label.text = ""
	_speaker_label.add_theme_font_size_override("font_size", 20)
	_speaker_label.add_theme_color_override("font_color", UI.GOLD)
	_speaker_label.add_theme_color_override("font_outline_color", Color(0.15, 0.1, 0.05, 0.9))
	_speaker_label.add_theme_constant_override("outline_size", 3)
	vbox.add_child(_speaker_label)

	_dialogue_label = Label.new()
	_dialogue_label.text = ""
	_dialogue_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_dialogue_label.add_theme_font_size_override("font_size", 24)
	_dialogue_label.add_theme_color_override("font_color", UI.INK)
	_dialogue_label.size_flags_vertical = Control.SIZE_EXPAND_FILL
	vbox.add_child(_dialogue_label)

	_continue_label = Label.new()
	_continue_label.text = "▶"
	_continue_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_continue_label.add_theme_font_size_override("font_size", 18)
	_continue_label.add_theme_color_override("font_color", UI.INK_SOFT)
	_continue_label.visible = false
	vbox.add_child(_continue_label)

	# Title overlay
	_title_label = Label.new()
	_title_label.anchor_left = 0.0
	_title_label.anchor_right = 1.0
	_title_label.anchor_top = 0.36
	_title_label.anchor_bottom = 0.50
	_title_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_title_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_title_label.add_theme_font_size_override("font_size", 64)
	_title_label.add_theme_color_override("font_color", Color("#fff4d8"))
	_title_label.add_theme_color_override("font_outline_color", Color(0.12, 0.08, 0.04, 0.95))
	_title_label.add_theme_constant_override("outline_size", 10)
	_title_label.visible = false
	_title_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_title_label)

	_subtitle_label = Label.new()
	_subtitle_label.anchor_left = 0.0
	_subtitle_label.anchor_right = 1.0
	_subtitle_label.anchor_top = 0.50
	_subtitle_label.anchor_bottom = 0.58
	_subtitle_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_subtitle_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_subtitle_label.add_theme_font_size_override("font_size", 28)
	_subtitle_label.add_theme_color_override("font_color", Color("#e8cfa0"))
	_subtitle_label.add_theme_color_override("font_outline_color", Color(0.1, 0.07, 0.04, 0.9))
	_subtitle_label.add_theme_constant_override("outline_size", 5)
	_subtitle_label.visible = false
	_subtitle_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_subtitle_label)

	_skip_label = Label.new()
	_skip_label.anchor_left = 0.0
	_skip_label.anchor_right = 0.98
	_skip_label.anchor_top = 0.02
	_skip_label.anchor_bottom = 0.08
	_skip_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_skip_label.vertical_alignment = VERTICAL_ALIGNMENT_TOP
	_skip_label.text = "Échap / clic droit : passer"
	_skip_label.add_theme_font_size_override("font_size", 16)
	_skip_label.add_theme_color_override("font_color", Color(1, 1, 1, 0.65))
	_skip_label.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.6))
	_skip_label.add_theme_constant_override("outline_size", 2)
	_skip_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_skip_label)


func _build_beats() -> void:
	_beats = [
		{
			"beat": Beat.FADE_IN,
			"duration": 1.2,
			"fade_target": 0.0,
			"fade_speed": 1.0,
		},
		{
			"beat": Beat.TITLE,
			"duration": 2.6,
			"title": INTRO_TITLE,
			"subtitle": INTRO_SUBTITLE,
			"fade_target": 0.0,
			"fade_speed": 1.0,
		},
		{
			"beat": Beat.BATTLEFIELD,
			"scene": "meadow",
			"fade_target": 0.0,
			"dialogue": [
				{"speaker": "Narrateur", "text": "Aux confins du royaume d'Aldoria, la frontière brûlait depuis des semaines."},
				{"speaker": "Narrateur", "text": "Pour Kael, jeune recrue du guet, c'était le baptême du feu. Sa première bataille."},
				{"speaker": "Lys", "text": "Reste près de nous, Kael. Garde ton bouclier levé et ton souffle calme."},
				{"speaker": "Kael", "text": "Je suis prêt. J'ai attendu ce jour toute ma vie."},
				{"speaker": "Bram", "text": "Prêt ou pas, reste vivant. C'est la seule règle qui compte aujourd'hui !"},
			],
		},
		{
			"beat": Beat.DRAGON_APPEAR,
			"scene": "meadow",
			"fade_target": 0.0,
			"flash": 0.25,
			"flash_color": Color(1.0, 0.7, 0.35, 0.8),
			"shake": 0.35,
			"dialogue": [
				{"speaker": "Narrateur", "text": "Le ciel se déchira. Un rugissement ancien fit trembler la plaine entière."},
				{"speaker": "Lys", "text": "Par les cieux... Non. Ce n'est pas possible."},
				{"speaker": "Kael", "text": "Un... dragon ? Ici ?!"},
			],
		},
		{
			"beat": Beat.DRAGON_ROAR,
			"scene": "meadow",
			"fade_target": 0.0,
			"shake": 0.8,
			"flash": 0.15,
			"flash_color": Color(1.0, 0.45, 0.2, 0.7),
			"dialogue": [
				{"speaker": "Narrateur", "text": "Ignarok, le Fléau des Cendres, plongea des nuages comme une montagne de feu et d'écailles."},
				{"speaker": "Bram", "text": "Formation ! Protégez Kael !"},
				{"speaker": "Dragon", "text": "GRRRRAAAAAAHHH !"},
			],
		},
		{
			"beat": Beat.PARTNERS_FALL,
			"scene": "meadow",
			"fade_target": 0.0,
			"shake": 0.55,
			"flash": 0.45,
			"flash_color": Color(1.0, 0.5, 0.15, 0.85),
			"dialogue": [
				{"speaker": "Narrateur", "text": "Le souffle du dragon balaya le champ de bataille. Les flammes dévorèrent tout."},
				{"speaker": "Lys", "text": "Kael... recule ! VITE !"},
				{"speaker": "Narrateur", "text": "Bram s'interposa, l'épée levée. Il disparut dans un mur de feu."},
				{"speaker": "Kael", "text": "BRAM ! LYS ! NON !"},
			],
		},
		{
			"beat": Beat.KAEL_STANDS,
			"scene": "meadow",
			"fade_target": 0.0,
			"shake": 0.25,
			"dialogue": [
				{"speaker": "Narrateur", "text": "La fumée se dissipa. Kael était seul. Ses partenaires ne se relevaient pas."},
				{"speaker": "Kael", "text": "Je... je ne fuirai pas. Pas comme ça."},
				{"speaker": "Narrateur", "text": "Tremblant, il leva son épée face au monstre."},
			],
		},
		{
			"beat": Beat.DRAGON_BLAST,
			"scene": "meadow",
			"fade_target": 0.0,
			"shake": 1.0,
			"flash": 0.9,
			"flash_color": Color(1.0, 0.35, 0.1, 1.0),
			"dialogue": [
				{"speaker": "Dragon", "text": "INSIGNIFIANT."},
				{"speaker": "Narrateur", "text": "D'un battement d'aile, le dragon déchaîna une tempête de flammes."},
			],
		},
		{
			"beat": Beat.KAEL_FALLS,
			"scene": "meadow",
			"fade_target": 0.0,
			"shake": 0.45,
			"dialogue": [
				{"speaker": "Kael", "text": "Aah— !"},
				{"speaker": "Narrateur", "text": "L'impact projeta Kael dans les airs. Le monde bascula."},
				{"speaker": "Narrateur", "text": "Le ciel, la terre, le feu... tout se confondit en un tourbillon noir."},
			],
		},
		{
			"beat": Beat.BLACKOUT,
			"scene": "black",
			"fade_target": 1.0,
			"fade_speed": 1.3,
			"duration": 2.4,
		},
		{
			"beat": Beat.WAKE_SHORE,
			"scene": "shore",
			"fade_target": 0.0,
			"fade_speed": 0.7,
			"dialogue": [
				{"speaker": "Narrateur", "text": "..."},
				{"speaker": "Narrateur", "text": "Le bruit des vagues. Le sel sur les lèvres. Une douleur sourde partout."},
				{"speaker": "Kael", "text": "Ngh... Où... où suis-je ?"},
			],
		},
		{
			"beat": Beat.LOOK_AROUND,
			"scene": "shore",
			"fade_target": 0.0,
			"dialogue": [
				{"speaker": "Narrateur", "text": "Kael se redressa péniblement. Devant lui s'étendait une plage inconnue, sous un ciel étranger."},
				{"speaker": "Kael", "text": "La bataille... Lys... Bram..."},
				{"speaker": "Kael", "text": "Tout le monde... Est-ce que quelqu'un a survécu ?"},
				{"speaker": "Narrateur", "text": "Aucune réponse. Seul le vent répondait, portant l'odeur d'une terre qu'il ne connaissait pas."},
			],
		},
		{
			"beat": Beat.RESOLVE,
			"scene": "shore",
			"fade_target": 0.0,
			"dialogue": [
				{"speaker": "Kael", "text": "Je ne sais pas où je suis... ni comment je suis arrivé ici."},
				{"speaker": "Kael", "text": "Mais je dois rentrer. Je dois savoir ce qui est arrivé aux autres."},
				{"speaker": "Narrateur", "text": "Sur ce continent inconnu, le voyage de Kael commençait à peine."},
			],
		},
		{
			"beat": Beat.FADE_OUT,
			"fade_target": 1.0,
			"fade_speed": 1.2,
			"duration": 1.4,
		},
		{
			"beat": Beat.DONE,
		},
	]


func _init_visuals() -> void:
	_partner_states = [
		{"name": "Lys", "x": 0.46, "y": 0.58, "alpha": 1.0, "fallen": 0.0, "color": Color("#7a5bd6"), "hair": Color("#e8d070")},
		{"name": "Bram", "x": 0.58, "y": 0.62, "alpha": 1.0, "fallen": 0.0, "color": Color("#b05a45"), "hair": Color("#6b4a30")},
	]
	_smoke_particles.clear()
	_embers.clear()
	_rain_drops.clear()
	for i in 24:
		_rain_drops.append({
			"x": randf(),
			"y": randf(),
			"speed": randf_range(0.15, 0.35),
			"len": randf_range(0.01, 0.025),
		})


func _apply_beat() -> void:
	if _beat < 0 or _beat >= _beats.size():
		_finish()
		return
	var data: Dictionary = _beats[_beat]
	_beat_time = 0.0
	_dialogue_index = 0
	_dialogue_char = 0.0
	_dialogue_done = false
	_awaiting_advance = false
	_auto_advance_timer = 0.0

	_fade_target = float(data.get("fade_target", _fade_target))
	_fade_speed = float(data.get("fade_speed", _fade_speed))
	if data.has("shake"):
		_shake = maxf(_shake, float(data["shake"]))
	if data.has("flash"):
		_flash = maxf(_flash, float(data["flash"]))
		_flash_color = data.get("flash_color", Color.WHITE)

	# Visual presets per beat
	match int(data["beat"]):
		Beat.FADE_IN:
			_fade = 1.0
			_fade_target = 0.0
			_vignette = 0.5
			_title_label.visible = false
			_subtitle_label.visible = false
			_dialogue_panel.visible = false
		Beat.TITLE:
			_title_label.text = str(data.get("title", INTRO_TITLE))
			_subtitle_label.text = str(data.get("subtitle", INTRO_SUBTITLE))
			_title_label.visible = true
			_subtitle_label.visible = true
			_title_label.modulate.a = 0.0
			_subtitle_label.modulate.a = 0.0
			_dialogue_panel.visible = false
			_vignette = 0.45
		Beat.BATTLEFIELD:
			_title_label.visible = false
			_subtitle_label.visible = false
			_dialogue_panel.visible = true
			_vignette = 0.28
			_sky_tint = Color(1.0, 0.96, 0.9)
			_dragon_alpha = 0.0
			_reset_partners()
		Beat.DRAGON_APPEAR:
			_dialogue_panel.visible = true
			_vignette = 0.35
			_sky_tint = Color(0.92, 0.82, 0.72)
			_spawn_embers(18)
		Beat.DRAGON_ROAR:
			_dialogue_panel.visible = true
			_vignette = 0.42
			_sky_tint = Color(0.85, 0.7, 0.6)
			_dragon_alpha = 1.0
			_spawn_embers(24)
		Beat.PARTNERS_FALL:
			_dialogue_panel.visible = true
			_vignette = 0.5
			_sky_tint = Color(0.72, 0.52, 0.45)
			_dragon_alpha = 1.0
			_spawn_embers(30)
			_spawn_smoke(Vector2(0.46, 0.58), 10)
			_spawn_smoke(Vector2(0.58, 0.62), 10)
		Beat.KAEL_STANDS:
			_dialogue_panel.visible = true
			_vignette = 0.55
			_sky_tint = Color(0.65, 0.48, 0.42)
			_dragon_alpha = 1.0
			_partner_states[0]["fallen"] = 1.0
			_partner_states[0]["alpha"] = 0.85
			_partner_states[1]["fallen"] = 1.0
			_partner_states[1]["alpha"] = 0.85
			_hero_stagger = 0.0
		Beat.DRAGON_BLAST:
			_dialogue_panel.visible = true
			_vignette = 0.6
			_sky_tint = Color(0.6, 0.38, 0.3)
			_dragon_fire = 1.0
			_spawn_embers(40)
		Beat.KAEL_FALLS:
			_dialogue_panel.visible = true
			_vignette = 0.65
			_hero_stagger = 1.0
		Beat.BLACKOUT:
			_dialogue_panel.visible = false
			_title_label.visible = false
			_subtitle_label.visible = false
			_vignette = 0.7
		Beat.WAKE_SHORE:
			_dialogue_panel.visible = true
			_vignette = 0.3
			_sky_tint = Color(0.85, 0.93, 1.0)
			_hero_x = 0.30
			_hero_y = 0.64
			_hero_alpha = 1.0
			_hero_fallen = 1.0
			_hero_stagger = 0.0
			_dragon_alpha = 0.0
			_shore_mist = 0.5
			_embers.clear()
			_smoke_particles.clear()
		Beat.LOOK_AROUND:
			_dialogue_panel.visible = true
			_vignette = 0.25
			_hero_fallen = 0.0
			_shore_mist = 0.25
		Beat.RESOLVE:
			_dialogue_panel.visible = true
			_vignette = 0.22
			_shore_mist = 0.15
		Beat.FADE_OUT:
			_dialogue_panel.visible = false
			_title_label.visible = false
			_subtitle_label.visible = false
		Beat.DONE:
			_finish()
			return

	# Start dialogue for beat
	if data.has("dialogue"):
		_dialogue_panel.visible = true
		_set_dialogue_line(0)
	else:
		if int(data["beat"]) != Beat.TITLE and int(data["beat"]) != Beat.FADE_IN and int(data["beat"]) != Beat.BLACKOUT and int(data["beat"]) != Beat.FADE_OUT:
			_dialogue_panel.visible = false


func _reset_partners() -> void:
	_partner_states[0]["alpha"] = 1.0
	_partner_states[0]["fallen"] = 0.0
	_partner_states[1]["alpha"] = 1.0
	_partner_states[1]["fallen"] = 0.0
	_hero_fallen = 0.0
	_hero_stagger = 0.0


func _set_dialogue_line(index: int) -> void:
	var data: Dictionary = _beats[_beat]
	var lines: Array = data.get("dialogue", [])
	if index < 0 or index >= lines.size():
		_dialogue_done = true
		_awaiting_advance = true
		_continue_label.visible = true
		return
	_dialogue_index = index
	_dialogue_char = 0.0
	_dialogue_done = false
	_awaiting_advance = false
	_continue_label.visible = false
	var line: Dictionary = lines[index]
	_speaker_label.text = str(line.get("speaker", ""))
	_dialogue_label.text = str(line.get("text", ""))
	_dialogue_label.visible_characters = 0


func _current_dialogue_text() -> String:
	var data: Dictionary = _beats[_beat]
	var lines: Array = data.get("dialogue", [])
	if _dialogue_index < 0 or _dialogue_index >= lines.size():
		return ""
	return str(lines[_dialogue_index].get("text", ""))


func _advance_dialogue_or_beat() -> void:
	var data: Dictionary = _beats[_beat]
	var lines: Array = data.get("dialogue", [])
	if not lines.is_empty():
		if not _dialogue_done:
			# Reveal full line
			_dialogue_char = 99999.0
			_dialogue_label.visible_characters = -1
			_dialogue_done = true
			_awaiting_advance = true
			_continue_label.visible = true
			return
		# Next line
		if _dialogue_index + 1 < lines.size():
			_set_dialogue_line(_dialogue_index + 1)
			return
	# Next beat
	_next_beat()


func _next_beat() -> void:
	if _transitioning:
		return
	_beat += 1
	if _beat >= _beats.size():
		_finish()
		return
	_apply_beat()


func _finish() -> void:
	if _transitioning:
		return
	_transitioning = true
	finished.emit()
	# If we are the main scene, change to Main. Otherwise just hide.
	if get_tree().current_scene == self:
		get_tree().change_scene_to_file("res://scenes/Main.tscn")
	else:
		queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if _transitioning:
		return
	if event.is_action_pressed("ui_cancel"):
		_finish()
		accept_event()
		return
	var advance := false
	if event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.pressed and (mb.button_index == MOUSE_BUTTON_LEFT or mb.button_index == MOUSE_BUTTON_RIGHT):
			if mb.button_index == MOUSE_BUTTON_RIGHT:
				_finish()
				accept_event()
				return
			advance = true
	elif event is InputEventKey:
		var k := event as InputEventKey
		if k.pressed and not k.echo:
			if k.keycode == KEY_ESCAPE:
				_finish()
				accept_event()
				return
			if k.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER, KEY_E, KEY_Z, KEY_W, KEY_UP, KEY_DOWN]:
				advance = true
	elif event is InputEventScreenTouch:
		var t := event as InputEventScreenTouch
		if t.pressed:
			advance = true

	if advance:
		accept_event()
		_handle_advance()


func _handle_advance() -> void:
	var data: Dictionary = _beats[_beat]
	var beat_id := int(data["beat"])
	if beat_id == Beat.TITLE:
		_next_beat()
		return
	if beat_id in [Beat.FADE_IN, Beat.BLACKOUT, Beat.FADE_OUT]:
		return
	if data.has("dialogue"):
		_advance_dialogue_or_beat()
	else:
		_next_beat()


func _process(delta: float) -> void:
	_time += delta
	_beat_time += delta
	_shake = maxf(0.0, _shake - delta * 1.8)
	_flash = maxf(0.0, _flash - delta * 1.6)
	_skip_hint_alpha = minf(1.0, _skip_hint_alpha + delta * 0.5)
	if _skip_label:
		_skip_label.modulate.a = 0.55 + 0.2 * sin(_time * 1.5)

	# Fade
	if absf(_fade - _fade_target) > 0.001:
		_fade = move_toward(_fade, _fade_target, _fade_speed * delta)
	else:
		_fade = _fade_target

	# Dialogue typewriter
	var data: Dictionary = _beats[_beat]
	var lines: Array = data.get("dialogue", [])
	if not lines.is_empty() and not _dialogue_done:
		_dialogue_char += delta * 38.0
		var full := _current_dialogue_text()
		var visible := mini(int(_dialogue_char), full.length())
		_dialogue_label.visible_characters = visible
		if visible >= full.length():
			_dialogue_done = true
			_awaiting_advance = true
			_continue_label.visible = true

	_continue_label.modulate.a = 0.45 + 0.55 * absf(sin(_time * 4.0)) if _continue_label.visible else 0.0

	# Beat-specific updates
	_update_beat_visuals(delta)

	# Auto-advance for beats without dialogue
	if lines.is_empty():
		var duration := float(data.get("duration", 0.0))
		if duration > 0.0 and _beat_time >= duration:
			_next_beat()

	_update_particles(delta)
	queue_redraw()


func _update_beat_visuals(delta: float) -> void:
	var beat_id := int(_beats[_beat]["beat"])
	match beat_id:
		Beat.TITLE:
			var a := clampf(_beat_time / 0.8, 0.0, 1.0)
			var out := clampf(1.0 - maxf(0.0, _beat_time - 2.0) / 0.6, 0.0, 1.0)
			var alpha := a * out
			_title_label.modulate.a = alpha
			_subtitle_label.modulate.a = clampf((_beat_time - 0.25) / 0.7, 0.0, 1.0) * out
		Beat.DRAGON_APPEAR:
			_dragon_alpha = move_toward(_dragon_alpha, 1.0, delta * 1.2)
			_dragon_x = move_toward(_dragon_x, 0.72, delta * 0.35)
			_dragon_y = 0.18 + sin(_time * 1.4) * 0.015
		Beat.DRAGON_ROAR:
			_dragon_alpha = 1.0
			_dragon_x = move_toward(_dragon_x, 0.68, delta * 0.15)
			_dragon_y = 0.17 + sin(_time * 2.2) * 0.02
			_dragon_scale = 0.75 + sin(_time * 3.0) * 0.01
		Beat.PARTNERS_FALL:
			_dragon_y = 0.17 + sin(_time * 2.0) * 0.015
			_dragon_fire = move_toward(_dragon_fire, 0.8, delta * 1.5)
			_partner_states[0]["fallen"] = move_toward(float(_partner_states[0]["fallen"]), 1.0, delta * 1.8)
			_partner_states[0]["alpha"] = move_toward(float(_partner_states[0]["alpha"]), 0.7, delta * 0.8)
			if _beat_time > 0.8:
				_partner_states[1]["fallen"] = move_toward(float(_partner_states[1]["fallen"]), 1.0, delta * 1.6)
				_partner_states[1]["alpha"] = move_toward(float(_partner_states[1]["alpha"]), 0.7, delta * 0.8)
			_hero_stagger = move_toward(_hero_stagger, 0.35, delta * 1.5)
		Beat.KAEL_STANDS:
			_dragon_y = 0.18 + sin(_time * 1.5) * 0.012
			_dragon_fire = move_toward(_dragon_fire, 0.2, delta * 1.0)
			_hero_stagger = move_toward(_hero_stagger, 0.0, delta * 2.0)
		Beat.DRAGON_BLAST:
			_dragon_y = 0.16 + sin(_time * 3.0) * 0.01
			_dragon_fire = move_toward(_dragon_fire, 1.0, delta * 3.0)
			_hero_stagger = move_toward(_hero_stagger, 1.0, delta * 4.0)
		Beat.KAEL_FALLS:
			_dragon_fire = move_toward(_dragon_fire, 0.0, delta * 0.8)
			_dragon_alpha = move_toward(_dragon_alpha, 0.4, delta * 0.3)
			_hero_fallen = move_toward(_hero_fallen, 1.0, delta * 1.2)
			_hero_alpha = move_toward(_hero_alpha, 0.0, delta * 0.5)
			_hero_y = move_toward(_hero_y, 0.72, delta * 0.08)
		Beat.WAKE_SHORE:
			_hero_fallen = move_toward(_hero_fallen, 0.3, delta * 0.25)
			_shore_mist = move_toward(_shore_mist, 0.2, delta * 0.15)
			_camera_pan = sin(_time * 0.25) * 0.008
		Beat.LOOK_AROUND:
			_hero_fallen = move_toward(_hero_fallen, 0.0, delta * 0.5)
			_camera_pan = sin(_time * 0.18) * 0.012
		Beat.RESOLVE:
			_camera_pan = move_toward(_camera_pan, 0.0, delta * 0.02)
			_shore_mist = move_toward(_shore_mist, 0.1, delta * 0.1)


func _spawn_embers(count: int) -> void:
	for i in count:
		_embers.append({
			"x": randf_range(0.3, 0.95),
			"y": randf_range(0.3, 0.8),
			"vx": randf_range(-0.03, 0.02),
			"vy": randf_range(-0.08, -0.02),
			"life": randf_range(0.6, 1.6),
			"max_life": 1.6,
			"size": randf_range(1.5, 3.5),
		})


func _spawn_smoke(pos: Vector2, count: int) -> void:
	for i in count:
		_smoke_particles.append({
			"x": pos.x + randf_range(-0.04, 0.04),
			"y": pos.y + randf_range(-0.02, 0.02),
			"vx": randf_range(-0.01, 0.01),
			"vy": randf_range(-0.05, -0.015),
			"life": randf_range(1.0, 2.2),
			"max_life": 2.2,
			"size": randf_range(10.0, 24.0),
		})


func _update_particles(delta: float) -> void:
	for i in range(_embers.size() - 1, -1, -1):
		var e: Dictionary = _embers[i]
		e["x"] = float(e["x"]) + float(e["vx"]) * delta
		e["y"] = float(e["y"]) + float(e["vy"]) * delta
		e["life"] = float(e["life"]) - delta
		if float(e["life"]) <= 0.0:
			_embers.remove_at(i)
	for i in range(_smoke_particles.size() - 1, -1, -1):
		var s: Dictionary = _smoke_particles[i]
		s["x"] = float(s["x"]) + float(s["vx"]) * delta
		s["y"] = float(s["y"]) + float(s["vy"]) * delta
		s["size"] = float(s["size"]) + delta * 8.0
		s["life"] = float(s["life"]) - delta
		if float(s["life"]) <= 0.0:
			_smoke_particles.remove_at(i)
	for drop in _rain_drops:
		drop["y"] = float(drop["y"]) + float(drop["speed"]) * delta
		drop["x"] = float(drop["x"]) - delta * 0.01
		if float(drop["y"]) > 1.05:
			drop["y"] = -0.05
			drop["x"] = randf()


func _draw() -> void:
	var w := size.x
	var h := size.y
	if w <= 0.0 or h <= 0.0:
		return

	var ox := randf_range(-1.0, 1.0) * _shake * 14.0
	var oy := randf_range(-1.0, 1.0) * _shake * 14.0
	draw_set_transform(Vector2(ox, oy))

	var beat_id := int(_beats[_beat]["beat"])
	var scene_name := str(_beats[_beat].get("scene", ""))

	if scene_name == "black" or beat_id == Beat.FADE_IN or beat_id == Beat.TITLE:
		_draw_title_bg(w, h)
	else:
		match scene_name:
			"meadow":
				_draw_meadow_scene(w, h)
			"shore":
				_draw_shore_scene(w, h)
			_:
				_draw_meadow_scene(w, h)

	_draw_particles(w, h)
	_draw_vignette(w, h)
	_draw_flash(w, h)

	draw_set_transform(Vector2.ZERO)
	_draw_fade(w, h)
	_draw_beat_hint(w, h)


func _draw_title_bg(w: float, h: float) -> void:
	for i in 12:
		var t := float(i) / 11.0
		var c := Color(0.04, 0.03, 0.07).lerp(Color(0.12, 0.08, 0.14), t)
		var band_h := h / 12.0
		draw_rect(Rect2(0, i * band_h, w, band_h + 1.0), c)
	# Subtle stars / embers
	var rng := RandomNumberGenerator.new()
	rng.seed = 42
	for i in 40:
		var sx := rng.randf() * w
		var sy := rng.randf() * h * 0.65
		var twinkle := 0.2 + 0.2 * sin(_time * 1.5 + float(i))
		draw_circle(Vector2(sx, sy), rng.randf_range(0.8, 2.0), Color(1.0, 0.9, 0.7, twinkle))
	# Ground silhouette
	draw_rect(Rect2(0, h * 0.72, w, h * 0.28), Color(0.02, 0.02, 0.04, 1.0))


func _draw_meadow_scene(w: float, h: float) -> void:
	# Sky
	var sky_top := Color(0.45, 0.62, 0.88).lerp(Color(0.35, 0.2, 0.2), 1.0 - _sky_tint.r)
	var sky_bottom := Color(0.78, 0.86, 0.72).lerp(Color(0.55, 0.3, 0.25), 1.0 - _sky_tint.g)
	for i in 16:
		var t := float(i) / 15.0
		var c := sky_top.lerp(sky_bottom, t)
		var band_h := h * 0.62 / 16.0
		draw_rect(Rect2(0, i * band_h, w, band_h + 1.0), c)

	# Distant hills
	_draw_hills(w, h, 0.48, Color(0.35, 0.42, 0.32, 0.9), 0.06)
	_draw_hills(w, h, 0.54, Color(0.3, 0.38, 0.28, 0.95), 0.04)

	# Ground
	var ground_y := h * 0.62
	for i in 10:
		var t := float(i) / 9.0
		var c := Color(0.42, 0.58, 0.3).lerp(Color(0.28, 0.42, 0.22), t)
		var band_h := (h - ground_y) / 10.0
		draw_rect(Rect2(0, ground_y + i * band_h, w, band_h + 1.0), c)

	# Battle line marks / scorched ground hints
	if int(_beats[_beat]["beat"]) >= Beat.PARTNERS_FALL:
		var scorch := Color(0.15, 0.1, 0.08, 0.25)
		draw_colored_polygon(PackedVector2Array([
			Vector2(w * 0.35, ground_y + h * 0.05),
			Vector2(w * 0.72, ground_y + h * 0.02),
			Vector2(w * 0.78, ground_y + h * 0.22),
			Vector2(w * 0.30, ground_y + h * 0.25),
		]), scorch)

	# Dragon
	if _dragon_alpha > 0.01:
		_draw_dragon(Vector2(w * _dragon_x, h * _dragon_y), w, h)

	# Dragon fire breath
	if _dragon_fire > 0.01:
		_draw_fire_breath(w, h)

	# Partners
	for i in _partner_states.size():
		var p: Dictionary = _partner_states[i]
		_draw_partner(Vector2(w * float(p["x"]), h * float(p["y"])), p, w, h)

	# Hero
	_draw_hero_figure(Vector2(w * _hero_x, h * _hero_y), w, h)


func _draw_shore_scene(w: float, h: float) -> void:
	# Sky - pale morning
	for i in 14:
		var t := float(i) / 13.0
		var c := Color(0.55, 0.72, 0.92).lerp(Color(0.82, 0.9, 0.95), t)
		var band_h := h * 0.55 / 14.0
		draw_rect(Rect2(0, i * band_h, w, band_h + 1.0), c)

	# Sun glow
	draw_circle(Vector2(w * 0.78, h * 0.22), 60.0, Color(1.0, 0.95, 0.8, 0.12))
	draw_circle(Vector2(w * 0.78, h * 0.22), 36.0, Color(1.0, 0.96, 0.85, 0.18))

	# Distant cliffs / unknown land
	_draw_hills(w, h, 0.42, Color(0.45, 0.52, 0.58, 0.55), 0.05)
	_draw_hills(w, h, 0.48, Color(0.38, 0.48, 0.5, 0.7), 0.035)

	# Sea
	var sea_y := h * 0.52
	for i in 10:
		var t := float(i) / 9.0
		var c := Color(0.28, 0.52, 0.72).lerp(Color(0.22, 0.42, 0.62), t)
		var band_h := (h * 0.72 - sea_y) / 10.0
		draw_rect(Rect2(0, sea_y + i * band_h, w, band_h + 1.0), c)
	# Waves
	for i in 8:
		var wy := sea_y + 20.0 + float(i) * 18.0
		var wx := sin(_time * 0.8 + float(i) * 0.7) * 18.0
		var alpha := 0.12 - float(i) * 0.008
		draw_line(Vector2(-20 + wx, wy), Vector2(w + 20 + wx, wy + sin(float(i)) * 3.0), Color(0.85, 0.93, 1.0, maxf(0.0, alpha)), 2.0)

	# Beach
	var beach_y := h * 0.70
	for i in 8:
		var t := float(i) / 7.0
		var c := Color(0.76, 0.68, 0.52).lerp(Color(0.62, 0.54, 0.4), t)
		var band_h := (h - beach_y) / 8.0
		draw_rect(Rect2(0, beach_y + i * band_h, w, band_h + 1.0), c)
	# Foam line
	draw_rect(Rect2(0, beach_y - 4.0, w, 6.0), Color(0.9, 0.95, 1.0, 0.25))

	# Distant strange structures silhouette
	draw_colored_polygon(PackedVector2Array([
		Vector2(w * 0.08, h * 0.50), Vector2(w * 0.10, h * 0.42), Vector2(w * 0.12, h * 0.50)
	]), Color(0.18, 0.22, 0.28, 0.35))
	draw_colored_polygon(PackedVector2Array([
		Vector2(w * 0.14, h * 0.50), Vector2(w * 0.15, h * 0.44), Vector2(w * 0.16, h * 0.43), Vector2(w * 0.17, h * 0.50)
	]), Color(0.18, 0.22, 0.28, 0.3))

	# Hero on shore
	_draw_hero_figure(Vector2(w * _hero_x, h * _hero_y), w, h)

	# Mist
	if _shore_mist > 0.01:
		draw_rect(Rect2(0, h * 0.55, w, h * 0.25), Color(0.85, 0.92, 1.0, _shore_mist * 0.18))


func _draw_hills(w: float, h: float, base_t: float, color: Color, amp: float) -> void:
	var pts := PackedVector2Array()
	pts.append(Vector2(0, h))
	pts.append(Vector2(0, h * base_t))
	for i in 13:
		var t := float(i) / 12.0
		var x := t * w
		var y := h * base_t - sin(t * PI * 2.2 + amp * 20.0) * h * amp - sin(t * PI * 5.1) * h * amp * 0.35
		pts.append(Vector2(x, y))
	pts.append(Vector2(w, h * base_t))
	pts.append(Vector2(w, h))
	draw_colored_polygon(pts, color)


func _draw_dragon(pos: Vector2, w: float, h: float) -> void:
	var s := minf(w, h) * 0.0011 * _dragon_scale
	var a := _dragon_alpha
	var body := Color(0.32, 0.12, 0.1, a)
	var belly := Color(0.55, 0.28, 0.18, a)
	var wing := Color(0.25, 0.08, 0.08, a * 0.95)
	var eye := Color(1.0, 0.75, 0.2, a)
	var glow := Color(1.0, 0.45, 0.1, a * 0.3)

	# Glow
	draw_circle(pos, 140.0 * s, glow)

	# Wings
	var wing_flap := sin(_time * 2.5) * 18.0 * s
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(-40, 10) * s,
		pos + Vector2(-180, -90 + wing_flap) * s,
		pos + Vector2(-120, -30) * s,
		pos + Vector2(-220, -10 + wing_flap * 0.6) * s,
		pos + Vector2(-90, 40) * s,
	]), wing)
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(40, 10) * s,
		pos + Vector2(160, -100 + wing_flap) * s,
		pos + Vector2(110, -30) * s,
		pos + Vector2(200, -20 + wing_flap * 0.6) * s,
		pos + Vector2(90, 40) * s,
	]), wing)

	# Tail
	var tail_wag := sin(_time * 1.8) * 12.0 * s
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(50, 40) * s,
		pos + Vector2(140, 30 + tail_wag) * s,
		pos + Vector2(170, 55 + tail_wag) * s,
		pos + Vector2(120, 70) * s,
		pos + Vector2(40, 60) * s,
	]), body)

	# Body
	draw_colored_polygon(_ellipse_pts(pos + Vector2(0, 30) * s, 95.0 * s, 55.0 * s, 20), body)
	draw_colored_polygon(_ellipse_pts(pos + Vector2(-5, 40) * s, 55.0 * s, 35.0 * s, 16), belly)

	# Neck & head
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(-60, 0) * s,
		pos + Vector2(-120, -30) * s,
		pos + Vector2(-150, -20) * s,
		pos + Vector2(-140, 20) * s,
		pos + Vector2(-70, 40) * s,
	]), body)
	draw_colored_polygon(_ellipse_pts(pos + Vector2(-145, -15) * s, 38.0 * s, 28.0 * s, 16), body)

	# Jaw
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(-170, -5) * s,
		pos + Vector2(-210, 5) * s,
		pos + Vector2(-175, 20) * s,
		pos + Vector2(-140, 15) * s,
	]), Color(0.28, 0.1, 0.09, a))

	# Horns
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(-140, -38) * s, pos + Vector2(-150, -75) * s, pos + Vector2(-130, -40) * s
	]), Color(0.5, 0.35, 0.2, a))
	draw_colored_polygon(PackedVector2Array([
		pos + Vector2(-125, -42) * s, pos + Vector2(-120, -72) * s, pos + Vector2(-112, -40) * s
	]), Color(0.5, 0.35, 0.2, a))

	# Eye
	draw_circle(pos + Vector2(-155, -20) * s, 7.0 * s, eye)
	draw_circle(pos + Vector2(-157, -20) * s, 3.0 * s, Color(0.1, 0.02, 0.0, a))
	draw_circle(pos + Vector2(-155, -20) * s, 12.0 * s, Color(1.0, 0.5, 0.1, a * 0.25))

	# Spines
	for i in 5:
		var sx := -60.0 + float(i) * 28.0
		var sy := -20.0 - float(i % 2) * 8.0
		draw_colored_polygon(PackedVector2Array([
			pos + Vector2(sx, sy) * s,
			pos + Vector2(sx + 10, sy - 22) * s,
			pos + Vector2(sx + 20, sy) * s,
		]), Color(0.45, 0.18, 0.12, a))


func _draw_fire_breath(w: float, h: float) -> void:
	var origin := Vector2(w * (_dragon_x - 0.12), h * (_dragon_y + 0.02))
	var target := Vector2(w * 0.38, h * 0.62)
	var dir := (target - origin).normalized()
	var perp := Vector2(-dir.y, dir.x)
	var length := origin.distance_to(target)
	var steps := 10
	var strength := _dragon_fire
	for i in steps:
		var t := float(i) / float(steps)
		var t2 := float(i + 1) / float(steps)
		var p1 := origin.lerp(target, t)
		var p2 := origin.lerp(target, t2)
		var width1 := (8.0 + t * 55.0) * strength
		var width2 := (8.0 + t2 * 55.0) * strength
		var wobble1 := sin(_time * 8.0 + t * 6.0) * 8.0 * strength
		var wobble2 := sin(_time * 8.0 + t2 * 6.0) * 8.0 * strength
		var c := Color(1.0, 0.85, 0.3, 0.7 * strength).lerp(Color(1.0, 0.25, 0.05, 0.55 * strength), t)
		var pts := PackedVector2Array([
			p1 + perp * (width1 + wobble1),
			p2 + perp * (width2 + wobble2),
			p2 - perp * (width2 - wobble2),
			p1 - perp * (width1 - wobble1),
		])
		draw_colored_polygon(pts, c)
	# Core glow
	draw_circle(target, 60.0 * strength, Color(1.0, 0.6, 0.15, 0.25 * strength))
	draw_circle(target, 30.0 * strength, Color(1.0, 0.9, 0.5, 0.35 * strength))


func _draw_partner(pos: Vector2, p: Dictionary, w: float, h: float) -> void:
	var s := minf(w, h) * 0.001
	var alpha: float = float(p.get("alpha", 1.0))
	var fallen: float = float(p.get("fallen", 0.0))
	var cloak: Color = p["color"]
	cloak.a = alpha
	var hair: Color = p["hair"]
	hair.a = alpha
	var skin := Color(0.92, 0.78, 0.65, alpha)
	var dark := Color(0.2, 0.18, 0.22, alpha)

	var draw_pos := pos
	var rot := 0.0
	if fallen > 0.01:
		rot = fallen * 1.2
		draw_pos = pos + Vector2(fallen * 18.0 * s * 20.0, fallen * 6.0 * s * 20.0)

	draw_set_transform(draw_pos, rot, Vector2.ONE)
	# Shadow
	draw_colored_polygon(_ellipse_pts(Vector2(0, 34) * s * 20.0, 22.0 * s * 20.0, 7.0 * s * 20.0, 12), Color(0, 0, 0, 0.2 * alpha * (1.0 - fallen * 0.5)))
	# Legs
	draw_rect(Rect2(Vector2(-10, 8) * s * 20.0, Vector2(8, 24) * s * 20.0), dark)
	draw_rect(Rect2(Vector2(2, 8) * s * 20.0, Vector2(8, 24) * s * 20.0), dark)
	# Body
	draw_rect(Rect2(Vector2(-14, -18) * s * 20.0, Vector2(28, 30) * s * 20.0), cloak)
	# Head
	draw_circle(Vector2(0, -30) * s * 20.0, 12.0 * s * 20.0, skin)
	# Hair
	draw_circle(Vector2(0, -34) * s * 20.0, 12.0 * s * 20.0, hair)
	draw_rect(Rect2(Vector2(-12, -34) * s * 20.0, Vector2(24, 6) * s * 20.0), hair)
	# Eyes
	draw_circle(Vector2(-4, -30) * s * 20.0, 2.0 * s * 20.0, Color(0.15, 0.12, 0.1, alpha))
	draw_circle(Vector2(4, -30) * s * 20.0, 2.0 * s * 20.0, Color(0.15, 0.12, 0.1, alpha))
	draw_set_transform(Vector2.ZERO)


func _draw_hero_figure(pos: Vector2, w: float, h: float) -> void:
	if _hero_alpha <= 0.01:
		return
	var s := minf(w, h) * 0.00105
	var alpha := _hero_alpha
	var skin := Color(0.92, 0.78, 0.65, alpha)
	var armor := Color(0.28, 0.48, 0.72, alpha)
	var dark := Color(0.18, 0.16, 0.2, alpha)
	var cape := Color(0.55, 0.22, 0.22, alpha)
	var hair := Color(0.36, 0.24, 0.16, alpha)

	var draw_pos := pos
	var rot := 0.0
	if _hero_fallen > 0.01:
		rot = _hero_fallen * 0.9
		draw_pos = pos + Vector2(_hero_fallen * 12.0, _hero_fallen * 8.0)
	var stagger_off := sin(_time * 10.0) * _hero_stagger * 3.0
	draw_pos.x += stagger_off

	draw_set_transform(draw_pos, rot, Vector2.ONE)
	var u := 20.0 * s
	# Shadow
	draw_colored_polygon(_ellipse_pts(Vector2(0, 36) * u, 24.0 * u, 7.0 * u, 12), Color(0, 0, 0, 0.22 * alpha * (1.0 - _hero_fallen * 0.6)))
	# Cape
	if _hero_fallen < 0.5:
		draw_colored_polygon(PackedVector2Array([
			Vector2(-8, -14) * u, Vector2(8, -14) * u, Vector2(18, 24) * u, Vector2(-18, 24) * u
		]), cape)
	# Legs
	draw_rect(Rect2(Vector2(-11, 10) * u, Vector2(9, 24) * u), dark)
	draw_rect(Rect2(Vector2(2, 10) * u, Vector2(9, 24) * u), dark)
	# Boots
	draw_rect(Rect2(Vector2(-12, 30) * u, Vector2(11, 6) * u), Color(0.35, 0.24, 0.16, alpha))
	draw_rect(Rect2(Vector2(1, 30) * u, Vector2(11, 6) * u), Color(0.35, 0.24, 0.16, alpha))
	# Body / armor
	draw_rect(Rect2(Vector2(-15, -18) * u, Vector2(30, 32) * u), armor)
	draw_rect(Rect2(Vector2(-15, -18) * u, Vector2(30, 6) * u), Color(0.38, 0.58, 0.82, alpha))
	# Belt
	draw_rect(Rect2(Vector2(-15, 8) * u, Vector2(30, 5) * u), Color(0.45, 0.32, 0.2, alpha))
	# Arms
	draw_rect(Rect2(Vector2(-24, -14) * u, Vector2(9, 24) * u), armor)
	draw_rect(Rect2(Vector2(15, -14) * u, Vector2(9, 24) * u), armor)
	# Sword (right hand)
	if _hero_fallen < 0.8:
		var sword_angle := -0.2 - _hero_stagger * 0.6
		draw_set_transform(draw_pos, rot + sword_angle, Vector2.ONE)
		draw_rect(Rect2(Vector2(22, -48) * u, Vector2(4, 44) * u), Color(0.78, 0.82, 0.88, alpha))
		draw_rect(Rect2(Vector2(16, -6) * u, Vector2(16, 4) * u), Color(0.55, 0.42, 0.2, alpha))
		draw_rect(Rect2(Vector2(22, -4) * u, Vector2(4, 12) * u), Color(0.4, 0.28, 0.15, alpha))
		draw_set_transform(draw_pos, rot, Vector2.ONE)
	# Head
	draw_circle(Vector2(0, -30) * u, 13.0 * u, skin)
	# Hair
	draw_circle(Vector2(0, -34) * u, 13.0 * u, hair)
	draw_rect(Rect2(Vector2(-13, -34) * u, Vector2(26, 6) * u), hair)
	# Eyes (determined look)
	var eye_col := Color(0.15, 0.12, 0.1, alpha)
	if _hero_fallen > 0.5:
		draw_line(Vector2(-6, -30) * u, Vector2(-2, -30) * u, eye_col, 2.0 * u)
		draw_line(Vector2(2, -30) * u, Vector2(6, -30) * u, eye_col, 2.0 * u)
	else:
		draw_circle(Vector2(-4, -30) * u, 2.2 * u, eye_col)
		draw_circle(Vector2(4, -30) * u, 2.2 * u, eye_col)
	draw_set_transform(Vector2.ZERO)


func _draw_particles(w: float, h: float) -> void:
	for e in _embers:
		var life_t: float = clampf(float(e["life"]) / float(e.get("max_life", 1.6)), 0.0, 1.0)
		var c := Color(1.0, 0.7, 0.2, life_t * 0.85).lerp(Color(1.0, 0.3, 0.05, life_t * 0.5), 1.0 - life_t)
		draw_circle(Vector2(float(e["x"]) * w, float(e["y"]) * h), float(e["size"]) * (0.5 + life_t * 0.5), c)
	for s in _smoke_particles:
		var life_t: float = clampf(float(s["life"]) / float(s.get("max_life", 2.2)), 0.0, 1.0)
		var c := Color(0.25, 0.22, 0.2, life_t * 0.22)
		draw_circle(Vector2(float(s["x"]) * w, float(s["y"]) * h), float(s["size"]), c)


func _draw_vignette(w: float, h: float) -> void:
	var steps := 8
	for i in steps:
		var t := float(i) / float(steps)
		var alpha := t * t * _vignette * 0.55
		var inset := (1.0 - t) * minf(w, h) * 0.3
		var rect := Rect2(inset * 0.5, inset * 0.35, w - inset, h - inset * 0.7)
		draw_rect(rect, Color(0, 0, 0, alpha), false, maxf(2.0, inset * 0.12 + 2.0))
	# Edge darkening
	draw_rect(Rect2(0, 0, w, h * 0.08), Color(0, 0, 0, _vignette * 0.35))
	draw_rect(Rect2(0, h * 0.92, w, h * 0.08), Color(0, 0, 0, _vignette * 0.45))
	draw_rect(Rect2(0, 0, w * 0.05, h), Color(0, 0, 0, _vignette * 0.25))
	draw_rect(Rect2(w * 0.95, 0, w * 0.05, h), Color(0, 0, 0, _vignette * 0.25))


func _draw_flash(w: float, h: float) -> void:
	if _flash <= 0.01:
		return
	var c := _flash_color
	c.a *= clampf(_flash, 0.0, 1.0)
	draw_rect(Rect2(0, 0, w, h), c)


func _draw_fade(w: float, h: float) -> void:
	if _fade <= 0.001:
		return
	draw_rect(Rect2(0, 0, w, h), Color(0, 0, 0, clampf(_fade, 0.0, 1.0)))


func _draw_beat_hint(_w: float, _h: float) -> void:
	# Continue indicator handled by UI label
	pass


func _ellipse_pts(center: Vector2, rx: float, ry: float, count: int = 16) -> PackedVector2Array:
	var pts := PackedVector2Array()
	for i in count:
		var a := TAU * float(i) / float(count)
		pts.append(center + Vector2(cos(a) * rx, sin(a) * ry))
	return pts
