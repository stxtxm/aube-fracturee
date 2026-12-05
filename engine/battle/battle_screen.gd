extends CanvasLayer
## Écran de combat (présentation de battle_model.gd) : menu de commandes,
## frappes et parades synchronisées (anneau doré), numéros de dégâts,
## arrêt sur image, secousses, éclairs, VFX, écran de résultats.
##   var result: String = await battle.start("gobelin", {"bg": "meadow"})  # "win" / "lose" / "flee"
## Tests : `auto_timing` ("perfect"/"good"/"miss") et `autopilot` (Callable → action)
## pilotent le combat sans intervention humaine.

signal finished(result: String)

const Model = preload("res://engine/battle/battle_model.gd")
const UI = preload("res://engine/ui/ui_theme.gd")
const Icons = preload("res://engine/ui/icons.gd")
const CHARACTER_SHADER = preload("res://assets/shaders/pixel_character.gdshader")
const HERO_TEX := preload("res://assets/hero_battle.png")
const VFX_TEX := preload("res://assets/vfx_sheet.png")
const BG_PATH := "res://assets/battle_bg_%s.png"
const VFX := {"slash": [0, 1, 2], "slash_gold": [3, 4], "slash_blue": [0, 1, 2], "burst": [3, 4, 3, 4], "heal": [5, 6], "claw": [7]}
const POSE := {"idle": 0, "dash": 2, "windup": 3, "strike": 4, "cast": 5, "hurt": 6, "victory": 7}

var model
var options: Dictionary = {}
var enemy_id := ""
var auto_timing := ""
var autopilot: Callable
var result := ""

var root: Control
var _shake_root: Control
var _bg: TextureRect
var _stage: Node2D
var _hero: Sprite2D
var _foe: Sprite2D
var _hero_shadow: Polygon2D
var _foe_shadow: Polygon2D
var _vfx: Sprite2D
var _ring: Node2D
var _aura: CPUParticles2D
var _sparks: CPUParticles2D
var _foe_panel: PanelContainer
var _hero_panel: PanelContainer
var _menu_panel: PanelContainer
var _menu_scroll: ScrollContainer
var _foe_name: Label
var _foe_bar: ProgressBar
var _foe_ghost: ProgressBar
var _foe_status: Label
var _hero_name: Label
var _hero_bar: ProgressBar
var _hero_hp: Label
var _hero_status: Label
var _ap_box: HBoxContainer
var _message: Label
var _menu: GridContainer
var _info: Label
var _hint: PanelContainer
var _hint_label: Label

var _hero_home := Vector2.ZERO
var _foe_home := Vector2.ZERO
var _hero_scale0 := Vector2.ONE
var _foe_scale0 := Vector2.ONE
var _hero_shadow_scale0 := Vector2.ONE
var _foe_shadow_scale0 := Vector2.ONE
var _squash_tweens: Dictionary = {}
var _hero_foot := 0.0
var _foe_foot := 0.0
var _portrait := false
var _unit := 1.0
var _hero_pose := "idle"
var _foe_frame := -1
var _time := 0.0
var _shake := 0.0
var _ring_radius := 0.0
var _ring_alpha := 0.0
var _ring_label := ""
var _press_ms := -1
var _listening := false
var _hints_shown: Dictionary = {}
var _choice_signal_value: Dictionary = {}

var _waiting_continue := false
var _continue_pressed := false

signal _action_chosen


func _ready() -> void:
	layer = 30
	process_mode = Node.PROCESS_MODE_ALWAYS


## Lance le combat et renvoie "win", "lose" ou "flee" à la fin.
func start(id: String, opts: Dictionary = {}) -> String:
	enemy_id = id
	options = opts
	model = Model.from_game(id, int(opts.get("seed", -1)))
	_build()
	var music := str(opts.get("music", "boss" if model.foe["boss"] else "battle"))
	Audio.play_music(music, 0.3)
	await _intro()
	while result.is_empty():
		result = await _hero_phase()
		if result.is_empty():
			result = await _foe_phase()
	Game.set_hp(maxi(int(model.hero["hp"]), 0))
	await _outro()
	finished.emit(result)
	return result


# --- Construction ---------------------------------------------------------

func _build() -> void:
	root = Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.theme = UI.build()
	add_child(root)
	_shake_root = Control.new()
	_shake_root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_shake_root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_shake_root)
	_bg = TextureRect.new()
	var bg_path := BG_PATH % str(options.get("bg", "meadow"))
	_bg.texture = load(bg_path) if ResourceLoader.exists(bg_path) else load(BG_PATH % "meadow")
	_bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_bg.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_shake_root.add_child(_bg)
	_stage = Node2D.new()
	_shake_root.add_child(_stage)
	_foe_shadow = _shadow(64.0)
	_hero_shadow = _shadow(46.0)
	var enemy: Dictionary = model.enemy
	_foe = Sprite2D.new()
	var sprite_path := str(enemy.get("sprite", ""))
	if not ResourceLoader.exists(sprite_path):
		sprite_path = str(enemy.get("fallback_sprite", ""))
	_foe.texture = load(sprite_path)
	_foe.hframes = int(enemy.get("frames", 4))
	_foe.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_foe.material = _character_material(Vector2(_foe.hframes, _foe.vframes))
	_foe_foot = _foot_offset(_foe.texture, _foe.vframes)
	_foe.offset.y = _foe_foot
	if enemy.has("tint"):
		_foe.self_modulate = Color(str(enemy["tint"]))
	_stage.add_child(_foe)
	_hero = Sprite2D.new()
	_hero.texture = HERO_TEX
	_hero.hframes = 8
	_hero.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_hero.material = _character_material(Vector2(_hero.hframes, _hero.vframes))
	_hero_foot = _foot_offset(HERO_TEX, _hero.vframes)
	_hero.offset.y = _hero_foot
	_stage.add_child(_hero)
	if enemy.has("aura"):
		_aura = CPUParticles2D.new()
		_aura.amount = 28
		_aura.lifetime = 1.4
		_aura.emission_shape = CPUParticles2D.EMISSION_SHAPE_SPHERE
		_aura.emission_sphere_radius = 70.0
		_aura.direction = Vector2.UP
		_aura.gravity = Vector2(0, -40)
		_aura.initial_velocity_min = 10.0
		_aura.initial_velocity_max = 30.0
		_aura.scale_amount_min = 3.0
		_aura.scale_amount_max = 6.0
		_aura.color = Color(str(enemy["aura"]), 0.55)
		var additive := CanvasItemMaterial.new()
		additive.blend_mode = CanvasItemMaterial.BLEND_MODE_ADD
		_aura.material = additive
		_stage.add_child(_aura)
	_vfx = Sprite2D.new()
	_vfx.texture = VFX_TEX
	_vfx.hframes = 8
	_vfx.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	_vfx.visible = false
	_vfx.z_index = 5
	_stage.add_child(_vfx)
	_sparks = CPUParticles2D.new()
	_sparks.emitting = false
	_sparks.one_shot = true
	_sparks.explosiveness = 0.95
	_sparks.amount = 22
	_sparks.lifetime = 0.5
	_sparks.spread = 180.0
	_sparks.gravity = Vector2(0, 380)
	_sparks.initial_velocity_min = 140.0
	_sparks.initial_velocity_max = 320.0
	_sparks.scale_amount_min = 3.0
	_sparks.scale_amount_max = 6.0
	_sparks.z_index = 6
	_stage.add_child(_sparks)
	_ring = Node2D.new()
	_ring.z_index = 8
	_ring.draw.connect(_draw_ring)
	_stage.add_child(_ring)
	_build_panels()
	_layout()
	root.resized.connect(_layout)


func _shadow(radius: float) -> Polygon2D:
	var shadow := Polygon2D.new()
	var points := PackedVector2Array()
	for i in 20:
		points.append(Vector2(cos(TAU * i / 20.0) * radius, sin(TAU * i / 20.0) * radius * 0.24))
	shadow.polygon = points
	shadow.color = Color(0.02, 0.03, 0.08, 0.4)
	_stage.add_child(shadow)
	return shadow


func _character_material(frame_grid: Vector2) -> ShaderMaterial:
	var material := ShaderMaterial.new()
	material.shader = CHARACTER_SHADER
	material.set_shader_parameter("frame_grid", frame_grid)
	return material


## Décalage vertical pour poser le bas du dessin (pieds) sur l'origine du sprite
## plutôt que de centrer la texture : sans ça les personnages semblent flotter.
func _foot_offset(texture: Texture2D, vframes: int) -> float:
	var frame_height := float(texture.get_height()) / maxf(float(vframes), 1.0)
	var image := texture.get_image()
	if image == null or image.is_empty():
		return -frame_height * 0.5
	return frame_height * 0.5 - float(image.get_used_rect().end.y)


func _build_panels() -> void:
	_foe_panel = PanelContainer.new()
	_foe_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER_SOFT, 12, 2, 0.9))
	root.add_child(_foe_panel)
	var foe_box := VBoxContainer.new()
	_foe_panel.add_child(foe_box)
	var foe_top := HBoxContainer.new()
	foe_box.add_child(foe_top)
	_foe_name = UI.label("", 21, UI.TEXT)
	_foe_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	foe_top.add_child(_foe_name)
	_foe_status = UI.label("", 17, UI.AP)
	foe_top.add_child(_foe_status)
	var bars := Control.new()
	bars.custom_minimum_size = Vector2(0, 14)
	foe_box.add_child(bars)
	_foe_ghost = UI.bar(Color("#ffffff"), 14)
	_foe_ghost.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	bars.add_child(_foe_ghost)
	_foe_bar = UI.bar(UI.HP_RED, 14)
	_foe_bar.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var transparent := StyleBoxEmpty.new()
	_foe_bar.add_theme_stylebox_override("background", transparent)
	bars.add_child(_foe_bar)
	_hero_panel = PanelContainer.new()
	_hero_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.BORDER, 14, 2, 0.94))
	root.add_child(_hero_panel)
	var hero_box := VBoxContainer.new()
	hero_box.add_theme_constant_override("separation", 6)
	_hero_panel.add_child(hero_box)
	var hero_top := HBoxContainer.new()
	hero_box.add_child(hero_top)
	_hero_name = UI.label("", 21, UI.TEXT)
	_hero_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	hero_top.add_child(_hero_name)
	_hero_status = UI.label("", 17, UI.GOOD)
	hero_top.add_child(_hero_status)
	_hero_hp = UI.label("", 18, UI.TEXT_DIM)
	hero_top.add_child(_hero_hp)
	_hero_bar = UI.bar(UI.HP_GREEN, 16)
	hero_box.add_child(_hero_bar)
	var ap_row := HBoxContainer.new()
	ap_row.add_theme_constant_override("separation", 6)
	hero_box.add_child(ap_row)
	ap_row.add_child(UI.label("Élan", 18, UI.AP))
	_ap_box = HBoxContainer.new()
	_ap_box.add_theme_constant_override("separation", 4)
	ap_row.add_child(_ap_box)
	_message = UI.outlined(UI.label("", 26, UI.GOLD_LIGHT), 8)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	UI.place(_message, Rect2(0.5, 0, 0.5, 0), Rect2(-360, 92, 360, 170))
	root.add_child(_message)
	_menu_panel = PanelContainer.new()
	_menu_panel.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.BORDER, 12, 2, 0.94))
	root.add_child(_menu_panel)
	_menu_scroll = ScrollContainer.new()
	_menu_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_menu_scroll.vertical_scroll_mode = ScrollContainer.SCROLL_MODE_AUTO
	_menu_panel.add_child(_menu_scroll)
	_menu = GridContainer.new()
	_menu.columns = 1
	_menu.add_theme_constant_override("h_separation", 8)
	_menu.add_theme_constant_override("v_separation", 8)
	_menu.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_menu_scroll.add_child(_menu)
	_info = UI.outlined(UI.label("", 18, UI.TEXT), 5)
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	UI.place(_info, Rect2(0, 1, 0, 1), Rect2(350, -110, 820, -20))
	_info.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	root.add_child(_info)
	_hint = PanelContainer.new()
	_hint.add_theme_stylebox_override("panel", UI.panel_style(UI.NIGHT, UI.GOLD, 12, 3, 0.95))
	UI.place(_hint, Rect2(0.5, 0, 0.5, 0), Rect2(-330, 180, 330, 180))
	_hint_label = UI.label("", 20, UI.TEXT)
	_hint_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_hint_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_hint.add_child(_hint_label)
	_hint.hide()
	root.add_child(_hint)
	_refresh_panels(false)


func _layout() -> void:
	var size := root.get_viewport_rect().size
	var insets := UI.safe_insets(size)
	var left := maxf(16.0, insets.x)
	var top := maxf(16.0, insets.y)
	var right := maxf(16.0, insets.z)
	var bottom := maxf(16.0, insets.w)
	_portrait = size.y >= size.x
	var compact := _portrait or size.x < 800.0 or size.y < 500.0
	var available_width := maxf(size.x - left - right, 220.0)
	var unit := clampf(minf(size.x / 1280.0, size.y / 620.0), 0.72, 1.35)
	if _portrait:
		# En portrait, la largeur décide : les personnages doivent occuper la scène.
		unit = clampf(size.x / 520.0, 1.0, 2.3)
	# Un redimensionnement pendant un écrasement laisserait une échelle de base périmée.
	_kill_squash(_hero)
	_kill_squash(_foe)
	if _portrait:
		_foe_home = Vector2(size.x * 0.29, size.y * 0.36)
		_hero_home = Vector2(size.x * 0.71, size.y * 0.47)
	else:
		_foe_home = Vector2(size.x * 0.27, size.y * 0.56)
		_hero_home = Vector2(size.x * 0.67, size.y * 0.63)
	_foe.scale = Vector2.ONE * float(model.enemy.get("scale", 3.0)) * unit
	_hero.scale = Vector2.ONE * 3.0 * unit
	_foe_scale0 = _foe.scale
	_hero_scale0 = _hero.scale
	_unit = unit
	_foe.position = _foe_home
	_hero.position = _hero_home
	_foe_shadow.position = _foe_home
	_hero_shadow.position = _hero_home
	_foe_shadow.scale = Vector2.ONE * float(model.enemy.get("scale", 3.0)) / 3.0 * unit
	_hero_shadow.scale = Vector2.ONE * unit
	_foe_shadow_scale0 = _foe_shadow.scale
	_hero_shadow_scale0 = _hero_shadow.scale
	_vfx.scale = Vector2.ONE * 3.2 * unit
	if _aura != null:
		_aura.position = _foe_home + Vector2(0, -70 * unit)
	var foe_width := minf(560.0 if _portrait else 420.0, available_width)
	var hero_width := minf(560.0 if _portrait else 420.0, available_width)
	if _portrait:
		# HUD en deux bandeaux fins en haut, pour laisser la scène libre.
		UI.place(_foe_panel, Rect2(0.5, 0, 0.5, 0), Rect2(-foe_width * 0.5, top, foe_width * 0.5, top))
		var foe_bottom := top + _foe_panel.get_combined_minimum_size().y + 8.0
		UI.place(_hero_panel, Rect2(0.5, 0, 0.5, 0), Rect2(-hero_width * 0.5, foe_bottom, hero_width * 0.5, foe_bottom))
	else:
		# Paysage : une plaque par coin haut, la scène et le bas restent dégagés.
		UI.place(_foe_panel, Rect2(0, 0, 0, 0), Rect2(left, top, left + foe_width, top))
		UI.place(_hero_panel, Rect2(1, 0, 1, 0), Rect2(-right - hero_width, top, -right, top))
	var menu_height := minf(maxf(size.y * 0.38, 200.0), 280.0)
	var menu_width := minf(520.0, available_width * 0.5)
	if _portrait:
		menu_height = minf(250.0, size.y * 0.26)
		menu_width = available_width
		var strip := menu_height + 44.0
		UI.place(_menu_panel, Rect2(0, 1, 1, 1), Rect2(left, -bottom - menu_height, -right, -bottom))
		UI.place(_info, Rect2(0, 1, 1, 1), Rect2(left, -bottom - strip, -right, -bottom - menu_height - 4))
		var message_height := minf(110.0, size.y * 0.1)
		UI.place(_message, Rect2(0.5, 1, 0.5, 1), Rect2(-available_width * 0.48, -bottom - strip - message_height, available_width * 0.48, -bottom - strip))
	else:
		UI.place(_menu_panel, Rect2(0, 1, 0, 1), Rect2(left, -bottom - menu_height, left + menu_width, -bottom))
		UI.place(_info, Rect2(0, 1, 0, 1), Rect2(left, -bottom - menu_height - 48, left + menu_width, -bottom - menu_height - 4))
		UI.place(_message, Rect2(0, 1, 1, 1), Rect2(left + menu_width + 16, -bottom - 130, -right, -bottom - 16))
	_menu.columns = 2 if available_width >= 640.0 else 1
	if _portrait:
		var hint_width := minf(660.0, available_width)
		var hint_height := minf(220.0, size.y * 0.18)
		UI.place(_hint, Rect2(0.5, 1, 0.5, 1), Rect2(-hint_width * 0.5, -bottom - menu_height - 44 - hint_height, hint_width * 0.5, -bottom - menu_height - 44))
	else:
		# À droite du menu, sous la scène : ne recouvre ni les personnages ni le HUD.
		var hint_left := left + menu_width + 16.0
		if size.x - right - hint_left >= 300.0:
			UI.place(_hint, Rect2(0, 1, 1, 1), Rect2(hint_left, -bottom - 220, -right, -bottom - 16))
		else:
			UI.fit_center(_hint, Vector2(minf(660.0, available_width), minf(300.0, size.y * 0.5)), 16)
	var small := 16 if _portrait else 18
	_foe_name.add_theme_font_size_override("font_size", small + 2)
	_foe_status.add_theme_font_size_override("font_size", small)
	_hero_name.add_theme_font_size_override("font_size", small + 2)
	_hero_status.add_theme_font_size_override("font_size", small)
	_hero_hp.add_theme_font_size_override("font_size", small + 1)
	_message.add_theme_font_size_override("font_size", 22 if _portrait else 26)


func _refresh_panels(animate: bool = true) -> void:
	var foe: Dictionary = model.foe
	var hero: Dictionary = model.hero
	_foe_name.text = "%s  Nv %d" % [foe["name"], foe["level"]]
	_foe_bar.max_value = foe["max_hp"]
	_foe_ghost.max_value = foe["max_hp"]
	var statuses: Array = []
	if foe["stun"]:
		statuses.append("Étourdi")
	if foe["harden"] > 0:
		statuses.append("Carapace")
	if foe["guard"]:
		statuses.append("En garde")
	if not foe["charging"].is_empty():
		statuses.append("Charge !")
	_foe_status.text = " · ".join(statuses)
	_hero_name.text = str(hero["name"])
	_hero_bar.max_value = hero["max_hp"]
	_hero_hp.text = "  %d/%d" % [hero["hp"], hero["max_hp"]]
	UI.tint_bar(_hero_bar, UI.hp_color(float(hero["hp"]) / maxf(hero["max_hp"], 1)))
	var hero_statuses: Array = []
	if hero["poison"] > 0:
		hero_statuses.append("Poison")
	if hero["guard"]:
		hero_statuses.append("Garde")
	_hero_status.text = " · ".join(hero_statuses) + "  " if not hero_statuses.is_empty() else ""
	if animate:
		var tween := create_tween().set_parallel()
		tween.tween_property(_foe_bar, "value", float(foe["hp"]), 0.18)
		tween.tween_property(_foe_ghost, "value", float(foe["hp"]), 0.5).set_delay(0.35)
		tween.tween_property(_hero_bar, "value", float(hero["hp"]), 0.25)
	else:
		_foe_bar.value = foe["hp"]
		_foe_ghost.value = foe["hp"]
		_hero_bar.value = hero["hp"]
	for child in _ap_box.get_children():
		_ap_box.remove_child(child)
		child.queue_free()
	for i in int(hero["max_ap"]):
		var pip := Label.new()
		pip.text = "◆" if i < int(hero["ap"]) else "◇"
		pip.add_theme_font_size_override("font_size", 22)
		pip.add_theme_color_override("font_color", UI.AP if i < int(hero["ap"]) else Color(0.5, 0.45, 0.4))
		_ap_box.add_child(pip)


# --- Déroulement -----------------------------------------------------------

func _intro() -> void:
	var enemy: Dictionary = model.enemy
	var drop_from := _foe_home + Vector2(0, -root.get_viewport_rect().size.y * 0.6)
	_foe.position = drop_from
	_hero.position = _hero_home + Vector2(260, 0)
	var tween := create_tween().set_parallel()
	tween.tween_property(_foe, "position", _foe_home, 0.45).set_trans(Tween.TRANS_BOUNCE).set_ease(Tween.EASE_OUT)
	tween.tween_property(_hero, "position", _hero_home, 0.35).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	_hero_pose = "dash"
	await tween.finished
	_hero_pose = "idle"
	_squash(_foe, _foe_scale0, 0.2)
	_squash(_hero, _hero_scale0, 0.15)
	_shake_screen(6.0 if model.foe["boss"] else 3.0)
	if model.foe["boss"]:
		Audio.play_sfx("boss_roar")
		Controls.vibrate("heavy")
		Screen.flash(Color(str(enemy.get("aura", "#ffffff")), 0.5), 0.4)
	var text := str(enemy.get("intro", "%s apparaît !" % model.foe["name"]))
	await _say(text, 1.1 if model.foe["boss"] else 0.7)
	if bool(options.get("tutorial", false)):
		await _show_hint("Choisis [Attaque], puis appuie sur %s quand l'anneau doré se referme sur l'ennemi : coup bien plus fort !" % _press_word())


func _hero_phase() -> String:
	var start: Dictionary = model.hero_turn_start()
	_refresh_panels()
	if int(start["poison"]) > 0:
		_popup(_hero_home + Vector2(0, -170), "-%d" % start["poison"], Color("#c77dff"), 30)
		_flash_sprite(_hero, Color(1.4, 0.7, 1.6))
		Audio.play_sfx("poison")
		await _wait(0.5)
		if model.is_over() == "lose":
			return "lose"
	if bool(start["stunned"]):
		await _say("%s est étourdi et ne peut pas agir !" % model.hero["name"], 0.9)
		return ""
	var action := await _choose_action()
	match str(action.get("type")):
		"attack":
			await _hero_strike("attack", "")
		"skill":
			await _hero_skill(str(action["id"]))
		"item":
			await _hero_item(str(action["id"]))
		"guard":
			var guard: Dictionary = model.guard()
			_hero_pose = "hurt"
			_squash(_hero, _hero_scale0, 0.12)
			Audio.play_sfx("guard")
			_popup(_hero_home + Vector2(0, -170), "Garde  +%d Élan" % guard["ap_gain"], UI.XP, 24)
			_refresh_panels()
			await _wait(0.5)
		"flee":
			var flee: Dictionary = model.flee(bool(options.get("can_flee", true)))
			if bool(flee["ok"]):
				Audio.play_sfx("flee")
				_hero.flip_h = true
				_hero_pose = "dash"
				var tween := create_tween()
				tween.tween_property(_hero, "position:x", _hero_home.x + 500, 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
				await tween.finished
				return "flee"
			await _say("Impossible de fuir !" if flee.get("blocked", false) else "La fuite a échoué !", 0.7)
	return model.is_over()


func _foe_phase() -> String:
	var plan: Dictionary = model.foe_plan()
	_refresh_panels()
	match str(plan["type"]):
		"stunned":
			_wobble(_foe)
			Audio.play_sfx("stun")
			await _say("%s est étourdi !" % model.foe["name"], 0.8)
		"telegraph":
			_foe_frame = 2
			_flash_sprite(_foe, Color(2.0, 0.8, 0.6), 0.6)
			Audio.play_sfx("charge")
			Controls.vibrate("medium")
			await _say(str(plan["move"]["telegraph"]), 1.2)
			_foe_frame = -1
			if bool(options.get("tutorial", false)) or not _hints_shown.has("telegraph"):
				_hints_shown["telegraph"] = true
				await _show_hint("Attaque chargée ! Choisis [Garde] pour réduire les dégâts de moitié, ou pare au bon moment.")
		"move":
			await _foe_move(plan["move"], bool(plan["charged"]))
	_refresh_panels()
	return model.is_over()


func _foe_move(move: Dictionary, charged: bool) -> void:
	await _say(str(move["name"]) + (" !!" if charged else ""), 0.55)
	if not move.has("power"):
		var buff: Dictionary = model.foe_buff(move)
		_foe_frame = 2
		Audio.play_sfx("buff")
		_flash_sprite(_foe, Color(1.6, 1.6, 2.2), 0.5)
		var label: String = {"guard": "En garde", "harden": "Carapace !", "heal": "+%d" % int(buff.get("heal", 0))}.get(str(buff["effect"]), "")
		_popup(_foe_home + Vector2(0, -200), label, UI.XP, 26)
		_refresh_panels()
		await _wait(0.6)
		_foe_frame = -1
		return
	if not _hints_shown.has("block") and (bool(options.get("tutorial", false)) or Game.level <= 1):
		_hints_shown["block"] = true
		await _show_hint("L'ennemi attaque ! Appuie sur %s juste avant l'impact pour parer." % _press_word())
	var hits := int(move.get("hits", 1))
	_squash(_foe, _foe_scale0, -0.1, 0.35)
	for i in hits:
		_foe_frame = 2
		var lunge_to := _hero_home + Vector2(-140, 0)
		var apex := _foe_home + Vector2(-85, -52 * _unit)
		var lead := 0.7 if i == 0 else 0.5
		var tween := create_tween()
		tween.tween_property(_foe, "position", _foe_home + Vector2(-26, 0), lead * 0.4).set_trans(Tween.TRANS_SINE)
		tween.tween_property(_foe, "position", apex, lead * 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
		tween.tween_property(_foe, "position", lunge_to, lead * 0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		_squash(_foe, _foe_scale0, -0.08, 0.3)
		var started := Time.get_ticks_msec()
		var timing := await _timing(_hero_home + Vector2(0, -80), lead, true)
		var wait_ms := int(lead * 1000.0) - (Time.get_ticks_msec() - started)
		if wait_ms > 0:
			await _wait(wait_ms / 1000.0)
		var hit: Dictionary = model.foe_hit(move, timing)
		_impact_on_hero(hit, charged)
		var back := create_tween()
		back.tween_property(_foe, "position", _foe_home, 0.3).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
		_refresh_panels()
		await _wait(0.35)
		if bool(hit["dead"]):
			break
	_foe_frame = -1
	_hero_pose = "idle"


func _impact_on_hero(hit: Dictionary, charged: bool) -> void:
	var block := str(hit["block"])
	var at := _hero_home + Vector2(0, -90)
	if block == "perfect":
		Audio.play_sfx("parry")
		Controls.vibrate("medium")
		_hero_pose = "strike"
		_spark(at, UI.GOLD_LIGHT)
		_popup(at + Vector2(0, -90), "PARADE !", UI.GOLD_LIGHT, 34)
		Screen.hit_stop(0.09)
	elif block == "good":
		Audio.play_sfx("guard")
		_hero_pose = "hurt"
		_spark(at, UI.XP)
		_popup(at + Vector2(0, -90), "Bloqué", UI.XP, 26)
		Screen.hit_stop(0.05)
	else:
		Audio.play_sfx("hit_crit" if charged else "hit")
		Controls.vibrate("heavy" if charged else "medium")
		_hero_pose = "hurt"
		_squash(_hero, _hero_scale0, 0.24 if block == "miss" else 0.15)
		_play_vfx(at, "claw")
		_flash_sprite(_hero, Color(2.2, 0.8, 0.8))
		Screen.hit_stop(0.08 if charged else 0.05)
	_shake_screen(14.0 if charged and block == "miss" else (7.0 if block == "miss" else 3.0))
	var knock := create_tween()
	knock.tween_property(_hero, "position:x", _hero_home.x + (24 if block == "miss" else 10), 0.06)
	knock.tween_property(_hero, "position:x", _hero_home.x, 0.22).set_trans(Tween.TRANS_BACK)
	_popup(at + Vector2(24, -30), str(hit["damage"]), Color.WHITE if block != "miss" else UI.BAD, 40 if charged else 34)
	if int(hit.get("ap_gain", 0)) > 0:
		_popup(at + Vector2(-60, 10), "+%d Élan" % hit["ap_gain"], UI.AP, 22)
	if hit.has("status"):
		var status := "Empoisonné !" if hit["status"] == "poison" else "Étourdi !"
		_popup(at + Vector2(0, -130), status, Color("#c77dff"), 26)
		Audio.play_sfx(str(hit["status"]))
	if int(hit.get("drained", 0)) > 0:
		_popup(_foe_home + Vector2(0, -200), "+%d" % hit["drained"], UI.GOOD, 28)


## Attaque de base ou technique offensive : élan, anneau de timing, impact.
func _hero_strike(kind: String, skill_id: String) -> Dictionary:
	var skill: Dictionary = model.skills.get(skill_id, {})
	var timed := kind == "attack" or bool(skill.get("timed", false))
	_hero_pose = "dash"
	var strike_from := _hero.position
	var strike_to := _foe_home + Vector2(170, 0)
	var dash_mid := strike_from.lerp(strike_to, 0.5) + Vector2(0, -54 * _unit)
	var dash := create_tween()
	dash.tween_property(_hero, "position", dash_mid, 0.11).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	dash.tween_property(_hero, "position", strike_to, 0.11).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	await dash.finished
	_hero_pose = "windup"
	_squash(_hero, _hero_scale0, -0.12, 0.32)
	Audio.play_sfx("swing", 0.85)
	var timing := "good"
	if timed:
		timing = await _timing(_foe_home + Vector2(0, -_foe_height() * 0.5), 0.62, false)
	else:
		await _wait(0.3)
	_hero_pose = "strike"
	var hit: Dictionary = model.attack(timing) if kind == "attack" else model.skill(skill_id, timing)
	var vfx := str(skill.get("vfx", "slash"))
	if timing == "perfect" and kind == "attack":
		vfx = "slash_gold"
	_strike_feedback(hit, vfx)
	await _wait(0.32)
	_hero_pose = "dash"
	var back := create_tween()
	var mid := strike_to.lerp(_hero_home, 0.55) + Vector2(0, -34 * _unit)
	back.tween_property(_hero, "position", mid, 0.12).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	back.tween_property(_hero, "position", _hero_home, 0.15).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_IN)
	await back.finished
	_hero_pose = "idle"
	_refresh_panels()
	await _after_foe_damage(hit)
	return hit


func _strike_feedback(hit: Dictionary, vfx: String) -> void:
	var at := _foe_home + Vector2(0, -_foe_height() * 0.5)
	var timing := str(hit.get("timing", "good"))
	var big := timing == "perfect" or bool(hit.get("crit", false))
	_play_vfx(at, vfx)
	_squash(_foe, _foe_scale0, 0.2 if big else 0.13)
	_flash_sprite(_foe, Color(3, 3, 3), 0.16)
	_foe_frame = 3
	Audio.play_sfx("hit_crit" if big else "hit", randf_range(0.95, 1.05))
	if timing == "perfect":
		Audio.play_sfx("perfect")
		_spark(at, UI.GOLD_LIGHT)
		_popup(at + Vector2(0, -110), "PARFAIT !", UI.GOLD_LIGHT, 36)
	elif timing == "good":
		_popup(at + Vector2(0, -110), "Bien", UI.TEXT, 26)
	else:
		_popup(at + Vector2(0, -110), "Raté…", UI.TEXT_DIM, 24)
	Controls.vibrate("heavy" if big else "medium")
	Screen.hit_stop(0.11 if big else 0.06)
	_shake_screen(12.0 if big else 6.0)
	var knock := create_tween()
	knock.tween_property(_foe, "position:x", _foe_home.x - (36 if big else 18), 0.06)
	knock.tween_property(_foe, "position:x", _foe_home.x, 0.3).set_trans(Tween.TRANS_BACK)
	knock.tween_callback(func() -> void: _foe_frame = -1)
	var text := str(hit["damage"])
	if bool(hit.get("crit", false)):
		text += " CRITIQUE"
	_popup(at + Vector2(-30, -40), text, UI.GOLD if big else Color.WHITE, 46 if big else 36)
	if int(hit.get("ap_gain", 0)) > 0:
		_popup(_hero_home + Vector2(0, -180), "+%d Élan" % hit["ap_gain"], UI.AP, 22)
	if bool(hit.get("stunned", false)):
		_popup(at + Vector2(40, -150), "Étourdi !", UI.AP, 26)
	if bool(hit.get("guarded", false)):
		_popup(at + Vector2(-60, -150), "Paré à moitié", UI.TEXT_DIM, 20)


func _after_foe_damage(hit: Dictionary) -> void:
	var phase: Dictionary = hit.get("phase", {})
	if not phase.is_empty() and not bool(hit.get("killed", false)):
		Audio.play_sfx("boss_roar")
		Controls.vibrate("heavy")
		Screen.flash(Color(str(model.enemy.get("aura", "#ffffff")), 0.7), 0.5)
		_shake_screen(16.0)
		_flash_sprite(_foe, Color(2.5, 1.5, 1.0), 0.8)
		await _say(str(phase.get("message", "")), 1.3)


func _hero_skill(id: String) -> void:
	var skill: Dictionary = model.skills.get(id, {})
	_flash_sprite(_hero, Color(2.0, 1.7, 1.0), 0.4)
	Audio.play_sfx("skill")
	await _say(str(skill.get("name", id)), 0.45)
	if skill.has("power"):
		await _hero_strike("skill", id)
		return
	_hero_pose = "cast"
	var result: Dictionary = model.skill(id)
	_play_vfx(_hero_home + Vector2(0, -80), "heal")
	Audio.play_sfx("heal")
	_popup(_hero_home + Vector2(0, -170), "+%d" % int(result.get("heal", 0)), UI.GOOD, 36)
	if bool(result.get("cured", false)):
		_popup(_hero_home + Vector2(0, -215), "Poison soigné", UI.GOOD, 22)
	_refresh_panels()
	await _wait(0.6)
	_hero_pose = "idle"


func _hero_item(id: String) -> void:
	var item := Content.item(id)
	Game.remove_item(id)
	var result: Dictionary = model.item(id)
	_hero_pose = "cast"
	Audio.play_sfx("heal" if result.has("heal") or result.get("cured", false) else "buff")
	_play_vfx(_hero_home + Vector2(0, -80), "heal")
	await _say(str(item.get("name", id)), 0.4)
	if result.has("heal"):
		_popup(_hero_home + Vector2(0, -170), "+%d" % int(result["heal"]), UI.GOOD, 36)
	if int(result.get("ap_gain", 0)) > 0:
		_popup(_hero_home + Vector2(0, -170), "+%d Élan" % result["ap_gain"], UI.AP, 30)
	if bool(result.get("cured", false)):
		_popup(_hero_home + Vector2(0, -215), "Poison soigné", UI.GOOD, 22)
	_refresh_panels()
	await _wait(0.5)
	_hero_pose = "idle"


func _outro() -> void:
	_hide_menu()
	match result:
		"win":
			await _victory()
		"lose":
			_hero_pose = "hurt"
			Audio.stop_music(0.6)
			Audio.play_sfx("defeat")
			var tween := create_tween().set_parallel()
			tween.tween_property(_hero, "rotation", 1.3, 0.6).set_trans(Tween.TRANS_BOUNCE)
			tween.tween_property(_hero, "modulate", Color(0.5, 0.5, 0.6), 0.8)
			await _say("%s s'effondre…" % model.hero["name"], 1.6)
		"flee":
			await _say("Tu prends la fuite !", 0.5)


func _victory() -> void:
	_foe_frame = 3
	_kill_squash(_foe)
	Audio.play_sfx("enemy_die")
	Controls.vibrate("heavy")
	_spark(_foe_home + Vector2(0, -_foe_height() * 0.5), Color(str(model.enemy.get("aura", "#ffe6a3"))))
	if model.foe["boss"]:
		for i in 3:
			_flash_sprite(_foe, Color(3, 3, 3), 0.12)
			_shake_screen(10.0)
			Audio.play_sfx("hit_crit", 0.8 + i * 0.1)
			await _wait(0.22)
		Audio.play_sfx("shatter")
	var fade := create_tween().set_parallel()
	fade.tween_property(_foe, "modulate", Color(2, 2, 2, 0), 0.6)
	fade.tween_property(_foe, "scale:y", _foe.scale.y * 1.3, 0.6)
	fade.tween_property(_foe, "scale:x", _foe.scale.x * 0.4, 0.6)
	fade.tween_property(_foe_shadow, "modulate:a", 0.0, 0.6)
	if _aura != null:
		_aura.emitting = false
	await fade.finished
	Audio.stop_music(0.3)
	Audio.jingle("victory")
	_hero_pose = "victory"
	await _wait(0.4)
	var rewards: Dictionary = model.rewards()
	Game.set_hp(int(model.hero["hp"]))
	Game.set_hp(Game.hp + int(Content.config.get("battle", {}).get("victory_heal", 0)))
	Game.add_gold(int(rewards["gold"]))
	for drop in rewards["drops"]:
		Game.add_item(drop)
	var growth: Dictionary = Game.gain_xp(int(rewards["xp"]))
	Game.steps_since_battle = 0
	await _results(rewards, growth)


func _results(rewards: Dictionary, growth: Dictionary) -> void:
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel", UI.panel_style(UI.PANEL, UI.GOLD, 16, 3, 0.96))
	UI.place(panel, Rect2(0.5, 0.5, 0.5, 0.5), Rect2(-300, -200, 300, 200))
	root.add_child(panel)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 8)
	panel.add_child(box)
	var title := UI.outlined(UI.label("VICTOIRE !", 44, UI.GOLD_LIGHT), 10)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(title)
	var xp_label := UI.label("XP +0", 24, UI.XP)
	box.add_child(xp_label)
	var gold_label := UI.label("Or +0", 24, UI.GOLD_LIGHT)
	box.add_child(gold_label)
	for drop in rewards["drops"]:
		box.add_child(UI.label("Butin : %s" % Content.item(drop).get("name", drop), 22, UI.GOOD))
	panel.pivot_offset = Vector2(300, 200)
	panel.scale = Vector2(0.6, 0.6)
	panel.modulate.a = 0.0
	var tween := create_tween().set_parallel()
	tween.tween_property(panel, "scale", Vector2.ONE, 0.35).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(panel, "modulate:a", 1.0, 0.2)
	tween.chain().tween_method(func(v: float) -> void: xp_label.text = "XP +%d" % int(v), 0.0, float(rewards["xp"]), 0.6)
	tween.parallel().tween_method(func(v: float) -> void: gold_label.text = "Or +%d" % int(v), 0.0, float(rewards["gold"]), 0.6)
	await tween.finished
	Audio.play_sfx("coin")
	if int(growth.get("levels", 0)) > 0:
		await _wait(0.2)
		Audio.jingle("level_up")
		Controls.vibrate("heavy")
		Screen.flash(Color(1, 0.9, 0.6, 0.5), 0.4)
		var before: Dictionary = growth["before"]
		var after: Dictionary = growth["after"]
		var level := UI.outlined(UI.label("NIVEAU %d !" % after["level"], 32, UI.GOLD), 8)
		level.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		box.add_child(level)
		box.add_child(UI.label("PV %d → %d   ATQ %d → %d   DÉF %d → %d" % [before["max_hp"], after["max_hp"], before["atk"], after["atk"], before["def"], after["def"]], 20, UI.TEXT))
		for id in growth.get("learned", []):
			box.add_child(UI.label("Nouvelle technique : %s !" % Content.skill(id).get("name", id), 21, UI.AP))
		_popup(_hero_home + Vector2(0, -200), "NIVEAU +%d" % growth["levels"], UI.GOLD, 34)
	var hint := UI.label("%s  Continuer" % Controls.glyph("accept") if Controls.device != Controls.TOUCH else "Touchez pour continuer", 18, UI.TEXT_DIM)
	hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	box.add_child(hint)
	await _wait_continue()


# --- Menu de commandes ----------------------------------------------------

func _choose_action() -> Dictionary:
	if autopilot.is_valid():
		await get_tree().process_frame
		return autopilot.call(self)
	_show_main_menu()
	await _action_chosen
	_hide_menu()
	return _choice_signal_value


func _show_main_menu() -> void:
	_clear_menu()
	_info.text = ""
	var entries := [
		["Attaque", "attack", {"type": "attack"}, "Frappe synchronisée : appuie au bon moment !"],
		["Techniques", "star", {"type": "menu_skills"}, "Dépense de l'Élan pour des coups spéciaux."],
		["Objets", "bag", {"type": "menu_items"}, "Utilise un objet du sac."],
		["Garde", "shield", {"type": "guard"}, "Divise les dégâts par deux ce tour et donne +1 Élan."],
		["Fuite", "run", {"type": "flee"}, "Tenter de s'enfuir."],
	]
	for entry in entries:
		var disabled: bool = entry[1] == "run" and (not bool(options.get("can_flee", true)) or model.foe["boss"])
		_add_command(entry[0], entry[1], entry[2], entry[3], disabled)
	_focus_first()


func _show_skills() -> void:
	_clear_menu()
	for id in model.hero.get("skills", []):
		var skill: Dictionary = model.skills.get(id, {})
		var label := "%s  ·  %d ◆" % [skill.get("name", id), int(skill.get("ap", 0))]
		_add_command(label, "star", {"type": "skill", "id": id}, str(skill.get("desc", "")), not model.can_use_skill(id))
	_add_command("Retour", "", {"type": "back"}, "", false)
	_focus_first()


func _show_items() -> void:
	_clear_menu()
	for id in Content.items:
		if model.can_use_item(id, Game.items):
			var item := Content.item(id)
			_add_command("%s  ×%d" % [item.get("name", id), Game.item_count(id)], str(item.get("icon", "bag")), {"type": "item", "id": id}, str(item.get("desc", "")), false)
	_add_command("Retour", "", {"type": "back"}, "", false)
	_focus_first()


func _add_command(text: String, icon: String, action: Dictionary, desc: String, disabled: bool) -> void:
	var wide := _menu.columns > 1
	var button := UI.button(text, Vector2(0 if wide else 310, 50), 18 if wide else 20)
	button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	button.alignment = HORIZONTAL_ALIGNMENT_LEFT
	button.icon = Icons.texture(icon) if not icon.is_empty() else null
	button.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
	button.disabled = disabled
	button.focus_entered.connect(func() -> void:
		_info.text = desc
		Audio.play_sfx("ui_move", 1.0, -8.0)
	)
	button.pressed.connect(_on_command.bind(action))
	_menu.add_child(button)


func _on_command(action: Dictionary) -> void:
	Audio.play_sfx("ui_confirm")
	Controls.vibrate("light")
	match str(action["type"]):
		"menu_skills":
			_show_skills()
		"menu_items":
			_show_items()
		"back":
			Audio.play_sfx("ui_cancel")
			_show_main_menu()
		_:
			_choice_signal_value = action
			_action_chosen.emit()


func _unhandled_input(event: InputEvent) -> void:
	if _menu != null and _menu.visible and _menu.get_child_count() > 0 and event.is_action_pressed("cancel"):
		var last: Button = _menu.get_child(_menu.get_child_count() - 1)
		if last.text == "Retour":
			get_viewport().set_input_as_handled()
			_on_command({"type": "back"})


func _clear_menu() -> void:
	for child in _menu.get_children():
		_menu.remove_child(child)
		child.queue_free()
	_menu.show()


func _hide_menu() -> void:
	if _menu != null:
		_clear_menu()
		_menu.hide()
		_info.text = ""


func _focus_first() -> void:
	await get_tree().process_frame
	for child in _menu.get_children():
		if child is Button and not child.disabled:
			child.grab_focus()
			return


# --- Timing ------------------------------------------------------------

## Anneau qui se referme sur `at` en `lead` secondes ; le joueur appuie (A,
## toucher, clic) au moment où il se referme. Renvoie perfect / good / miss.
func _timing(at: Vector2, lead: float, defend: bool) -> String:
	var windows: Dictionary = Content.config.get("battle", {}).get("timing", {})
	_ring.position = at
	_ring_label = _press_word()
	_ring_alpha = 1.0
	_press_ms = -1
	var start := Time.get_ticks_msec()
	var tween := create_tween()
	_ring_radius = 110.0
	tween.tween_property(self, "_ring_radius", 30.0, lead)
	if not auto_timing.is_empty():
		await _wait(lead)
		_ring_alpha = 0.0
		return auto_timing
	_listening = true
	var late := float(windows.get("good", 0.2)) * (2.0 if bool(Settings.get_value("timing_assist")) else 1.0)
	var deadline := start + int((lead + late) * 1000.0)
	while _press_ms < 0 and Time.get_ticks_msec() < deadline:
		await get_tree().process_frame
	_listening = false
	_ring_alpha = 0.0
	if _press_ms < 0:
		return "miss"
	var offset := (_press_ms - start) / 1000.0 - lead
	return Model.judge(offset, windows, bool(Settings.get_value("timing_assist")))


func _input(event: InputEvent) -> void:
	if not (_listening and _press_ms < 0) and not _waiting_continue:
		return
	var pressed := event.is_action_pressed("accept")
	if event is InputEventScreenTouch and event.pressed:
		pressed = true
	elif event is InputEventMouseButton and event.pressed and event.device != InputEvent.DEVICE_ID_EMULATION:
		pressed = true
	if not pressed:
		return
	get_viewport().set_input_as_handled()
	if _waiting_continue:
		_continue_pressed = true
	else:
		_press_ms = Time.get_ticks_msec()


func _draw_ring() -> void:
	if _ring_alpha <= 0.0:
		return
	var close := clampf((110.0 - _ring_radius) / 80.0, 0.0, 1.0)
	var color := UI.GOLD_LIGHT.lerp(Color.WHITE, close)
	_ring.draw_arc(Vector2.ZERO, 30.0, 0.0, TAU, 40, Color(1, 1, 1, 0.5 * _ring_alpha), 3.0, true)
	_ring.draw_arc(Vector2.ZERO, _ring_radius, 0.0, TAU, 48, Color(color, _ring_alpha), 5.0, true)
	var font := ThemeDB.fallback_font
	var size := font.get_string_size(_ring_label, HORIZONTAL_ALIGNMENT_CENTER, -1, 24)
	_ring.draw_string_outline(font, Vector2(-size.x * 0.5, 9), _ring_label, HORIZONTAL_ALIGNMENT_LEFT, -1, 24, 6, Color(0, 0, 0, 0.8))
	_ring.draw_string(font, Vector2(-size.x * 0.5, 9), _ring_label, HORIZONTAL_ALIGNMENT_LEFT, -1, 24, Color(1, 1, 1, _ring_alpha))


func _press_word() -> String:
	return "Toucher" if Controls.device == Controls.TOUCH else Controls.glyph("accept")


# --- Effets --------------------------------------------------------------

func _process(delta: float) -> void:
	if _hero == null:
		return
	_time += delta
	_hero.frame = POSE.get(_hero_pose, 0) if _hero_pose != "idle" else (0 if int(_time * 2.2) % 2 == 0 else 1)
	var foe_frames: int = _foe.hframes
	_foe.frame = clampi(_foe_frame, 0, foe_frames - 1) if _foe_frame >= 0 else (0 if int(_time * 2.4) % 2 == 0 else 1)
	_foe.offset.y = _foe_foot + (sin(_time * 3.0) * 1.5 if _foe_frame < 0 and result.is_empty() else 0.0)
	_hero.offset.y = _hero_foot + (sin(_time * 2.2 + 1.3) * 1.2 if _hero_pose == "idle" and result.is_empty() else 0.0)
	_update_shadow(_foe_shadow, _foe, _foe_home, _foe_shadow_scale0)
	_update_shadow(_hero_shadow, _hero, _hero_home, _hero_shadow_scale0)
	_ring.queue_redraw()
	if _shake > 0.1:
		_shake_root.position = Vector2(randf_range(-1, 1), randf_range(-1, 1)) * _shake
		_shake = lerpf(_shake, 0.0, clampf(delta * 10.0, 0.0, 1.0))
	else:
		_shake_root.position = Vector2.ZERO


func _shake_screen(power: float) -> void:
	_shake = maxf(_shake, power)


func _flash_sprite(sprite: Sprite2D, color: Color, time: float = 0.25) -> void:
	sprite.modulate = color
	create_tween().tween_property(sprite, "modulate", Color.WHITE, time)


## Écrasement au sol (amount > 0) ou étirement (amount < 0), puis retour à l'échelle de base.
## Un seul écrasement à la fois par sprite : le précédent est interrompu.
func _squash(sprite: Sprite2D, base: Vector2, amount: float, time: float = 0.24) -> void:
	_kill_squash(sprite)
	var a := absf(amount)
	var first := Vector2(base.x * (1.0 + a * 0.5), base.y * (1.0 - a)) if amount > 0.0 else Vector2(base.x * (1.0 - a * 0.4), base.y * (1.0 + a * 0.7))
	var tween := create_tween()
	_squash_tweens[sprite] = tween
	tween.tween_property(sprite, "scale", first, time * 0.3).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
	tween.tween_property(sprite, "scale", base, time * 0.7).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.finished.connect(func() -> void:
		if _squash_tweens.get(sprite) == tween:
			_squash_tweens.erase(sprite)
	)


func _kill_squash(sprite: Sprite2D) -> void:
	var tween: Tween = _squash_tweens.get(sprite)
	if tween != null and tween.is_valid():
		tween.kill()
	_squash_tweens.erase(sprite)


## Garde l'ombre collée au sol : suit le sprite en x, reste à la hauteur d'accueil,
## et rétrécit quand le personnage est en l'air.
func _update_shadow(shadow: Polygon2D, sprite: Sprite2D, home: Vector2, base_scale: Vector2) -> void:
	var lift := maxf(home.y - sprite.position.y, 0.0)
	shadow.position = Vector2(sprite.position.x, home.y)
	shadow.scale = base_scale * (1.0 - 0.45 * clampf(lift / 160.0, 0.0, 1.0))


func _wobble(sprite: Sprite2D) -> void:
	var tween := create_tween()
	for i in 4:
		tween.tween_property(sprite, "rotation", 0.12 if i % 2 == 0 else -0.12, 0.08)
	tween.tween_property(sprite, "rotation", 0.0, 0.08)


func _spark(at: Vector2, color: Color) -> void:
	_sparks.position = at
	_sparks.color = color
	_sparks.restart()
	_sparks.emitting = true


func _play_vfx(at: Vector2, name: String) -> void:
	var frames: Array = VFX.get(name, VFX["slash"])
	_vfx.position = at
	_vfx.visible = true
	_vfx.modulate = Color(0.7, 0.85, 1.6) if name == "slash_blue" else Color.WHITE
	var tween := create_tween()
	for frame in frames:
		tween.tween_callback(func() -> void: _vfx.frame = int(frame))
		tween.tween_interval(0.06)
	tween.tween_callback(func() -> void: _vfx.visible = false)


## Nombre/texte qui jaillit, rebondit et s'efface.
func _popup(at: Vector2, text: String, color: Color, size: int) -> void:
	if text.is_empty():
		return
	var label := UI.outlined(UI.label(text, size, color), maxi(size / 5, 4))
	label.position = at - Vector2(text.length() * size * 0.28, 0)
	label.pivot_offset = Vector2(text.length() * size * 0.28, size * 0.5)
	label.scale = Vector2(0.3, 0.3)
	label.z_index = 20
	_stage.add_child(label)
	var drift := randf_range(-20.0, 20.0)
	var tween := label.create_tween().set_parallel()
	tween.tween_property(label, "scale", Vector2.ONE, 0.22).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
	tween.tween_property(label, "position", label.position + Vector2(drift, -46), 0.7).set_trans(Tween.TRANS_CUBIC).set_ease(Tween.EASE_OUT)
	tween.tween_property(label, "modulate:a", 0.0, 0.35).set_delay(0.75)
	tween.chain().tween_callback(label.queue_free)


func _say(text: String, hold: float) -> void:
	_message.text = text
	_message.modulate.a = 0.0
	_message.scale = Vector2(1.1, 1.1)
	_message.pivot_offset = _message.size * 0.5
	var tween := create_tween().set_parallel()
	tween.tween_property(_message, "modulate:a", 1.0, 0.12)
	tween.tween_property(_message, "scale", Vector2.ONE, 0.2)
	await _wait(hold)
	var out := create_tween()
	out.tween_property(_message, "modulate:a", 0.0, 0.15)


func _show_hint(text: String) -> void:
	if autopilot.is_valid():
		return
	_hint_label.text = text + "\n\n" + ("Touchez pour continuer" if Controls.device == Controls.TOUCH else "%s pour continuer" % Controls.glyph("accept"))
	_hint.show()
	_hint.modulate.a = 0.0
	create_tween().tween_property(_hint, "modulate:a", 1.0, 0.2)
	Audio.play_sfx("ui_open")
	await _wait_continue()
	_hint.hide()


func _wait_continue() -> void:
	if autopilot.is_valid():
		await _wait(0.2)
		return
	await _wait(0.35)
	_continue_pressed = false
	_waiting_continue = true
	while not _continue_pressed:
		await get_tree().process_frame
	_waiting_continue = false
	Audio.play_sfx("ui_confirm", 1.0, -6.0)


func _wait(seconds: float) -> void:
	await get_tree().create_timer(seconds).timeout


func _foe_height() -> float:
	# Échelle de base : un écrasement en cours ne doit pas déplacer les popups.
	return _foe.texture.get_height() * _foe_scale0.y
