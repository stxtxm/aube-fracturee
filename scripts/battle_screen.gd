extends Control

# Écran de combat pixel-art style Final Fantasy : décors, sprites animés, VFX et HUD dédié.

signal finished(result: Dictionary)

const Model = preload("res://scripts/battle_model.gd")
const UI = preload("res://scripts/ui_theme.gd")

const HERO_BATTLE_TEX := preload("res://assets/hero_battle.png")
const VFX_TEX := preload("res://assets/vfx_sheet.png")
const BG_TEXTURES := {
    "meadow": preload("res://assets/battle_bg_meadow.png"),
    "forest": preload("res://assets/battle_bg_forest.png"),
    "shore": preload("res://assets/battle_bg_shore.png"),
}
const ENEMY_TEXTURES := {
    "gobelin": preload("res://assets/enemies/enemy_gobelin.png"),
    "slime": preload("res://assets/enemies/enemy_slime.png"),
    "loup": preload("res://assets/enemies/enemy_loup.png"),
    "corbeau": preload("res://assets/enemies/enemy_corbeau.png"),
    "golem": preload("res://assets/enemies/enemy_golem.png"),
    "spectre": preload("res://assets/enemies/enemy_spectre.png"),
}

var model
var busy := false

var _built := false
var _biome := "meadow"
var _time := 0.0
var _hero_pose_override := -1
var _foe_frame_override := -1
var _hero_anim_offset := Vector2.ZERO
var _foe_anim_offset := Vector2.ZERO
var _screen_shake := 0.0
var _foe_dead := false
var _allow_flee := true
var _tutorial := false

var _stage: Control
var _bg_rect: TextureRect
var _hero_shadow: Polygon2D
var _foe_shadow: Polygon2D
var _hero_sprite: Sprite2D
var _foe_sprite: Sprite2D
var _vfx_sprite: Sprite2D
var _hit_burst: CPUParticles2D
var _ambient_motes: CPUParticles2D

var _foe_panel: PanelContainer
var _foe_name: Label
var _foe_level: Label
var _foe_bar: ProgressBar
var _foe_hp_text: Label
var _hero_panel: PanelContainer
var _hero_name: Label
var _hero_bar: ProgressBar
var _hero_hp_text: Label
var _message: Label
var _attack_button: Button
var _heal_button: Button
var _flee_button: Button
var _foe_bar_tween: Tween
var _hero_bar_tween: Tween


func _ready() -> void:
    mouse_filter = Control.MOUSE_FILTER_STOP
    _build_ui()
    set_process(true)
    resized.connect(_layout_stage)
    if model != null:
        _apply_assets()
        _refresh(false)
    _layout_stage()


func setup(data: Dictionary) -> void:
    model = Model.new(data)
    _biome = str(data.get("biome", "meadow"))
    _allow_flee = bool(data.get("allow_flee", true))
    _tutorial = bool(data.get("tutorial", false))
    _foe_dead = false
    _hero_pose_override = -1
    _foe_frame_override = -1
    _hero_anim_offset = Vector2.ZERO
    _foe_anim_offset = Vector2.ZERO
    _build_ui()
    _apply_assets()
    _refresh(false)
    _layout_stage()
    _play_intro_anim()
    busy = false
    _set_buttons(true)
    if _tutorial:
        _set_message("Un %s surgit ! Attaque pour frapper, Soin pour récupérer des PV." % model.foe_name)
    else:
        _set_message("Un %s sauvage apparaît !" % model.foe_name)


func _build_ui() -> void:
    if _built:
        return
    _built = true
    theme = UI.build_battle_theme()

    # Fond pixel-art plein écran
    _bg_rect = TextureRect.new()
    _bg_rect.texture = BG_TEXTURES["meadow"]
    _bg_rect.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    _bg_rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    _bg_rect.stretch_mode = TextureRect.STRETCH_SCALE
    _bg_rect.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _bg_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_bg_rect)

    # Scène des combattants (ombres, sprites, VFX)
    _stage = Control.new()
    _stage.name = "BattleStage"
    _stage.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    _stage.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(_stage)

    _foe_shadow = Polygon2D.new()
    _foe_shadow.polygon = _ellipse_pts(58.0, 14.0)
    _foe_shadow.color = Color(0.05, 0.08, 0.12, 0.34)
    _stage.add_child(_foe_shadow)

    _hero_shadow = Polygon2D.new()
    _hero_shadow.polygon = _ellipse_pts(48.0, 12.0)
    _hero_shadow.color = Color(0.05, 0.08, 0.12, 0.34)
    _stage.add_child(_hero_shadow)

    _foe_sprite = Sprite2D.new()
    _foe_sprite.texture = ENEMY_TEXTURES["gobelin"]
    _foe_sprite.hframes = 4
    _foe_sprite.vframes = 1
    _foe_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    _foe_sprite.scale = Vector2(3.0, 3.0)
    _stage.add_child(_foe_sprite)

    _hero_sprite = Sprite2D.new()
    _hero_sprite.texture = HERO_BATTLE_TEX
    _hero_sprite.hframes = 8
    _hero_sprite.vframes = 1
    _hero_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    _hero_sprite.scale = Vector2(3.0, 3.0)
    _stage.add_child(_hero_sprite)

    _vfx_sprite = Sprite2D.new()
    _vfx_sprite.texture = VFX_TEX
    _vfx_sprite.hframes = 8
    _vfx_sprite.vframes = 1
    _vfx_sprite.texture_filter = CanvasItem.TEXTURE_FILTER_NEAREST
    _vfx_sprite.scale = Vector2(3.2, 3.2)
    _vfx_sprite.visible = false
    _stage.add_child(_vfx_sprite)

    _hit_burst = CPUParticles2D.new()
    _hit_burst.emitting = false
    _hit_burst.one_shot = true
    _hit_burst.explosiveness = 0.95
    _hit_burst.amount = 14
    _hit_burst.lifetime = 0.36
    _hit_burst.spread = 180.0
    _hit_burst.gravity = Vector2(0, 140)
    _hit_burst.initial_velocity_min = 65.0
    _hit_burst.initial_velocity_max = 155.0
    _hit_burst.scale_amount_min = 3.5
    _hit_burst.scale_amount_max = 6.5
    _stage.add_child(_hit_burst)

    _ambient_motes = CPUParticles2D.new()
    _ambient_motes.position = Vector2(640, 260)
    _ambient_motes.emission_shape = CPUParticles2D.EMISSION_SHAPE_RECTANGLE
    _ambient_motes.emission_rect_extents = Vector2(560, 180)
    _ambient_motes.amount = 16
    _ambient_motes.lifetime = 4.2
    _ambient_motes.preprocess = 1.5
    _ambient_motes.direction = Vector2(0.5, -0.3)
    _ambient_motes.spread = 45.0
    _ambient_motes.gravity = Vector2(0, -4)
    _ambient_motes.initial_velocity_min = 10.0
    _ambient_motes.initial_velocity_max = 22.0
    _ambient_motes.scale_amount_min = 2.5
    _ambient_motes.scale_amount_max = 4.5
    _ambient_motes.color = Color(1.0, 0.94, 0.72, 0.35)
    _stage.add_child(_ambient_motes)

    # Panneau ennemi haut-gauche
    _foe_panel = PanelContainer.new()
    _place(_foe_panel, 0.0, 0.0, 0.0, 0.0, 24.0, 22.0, 420.0, 132.0)
    add_child(_foe_panel)
    var foe_box := VBoxContainer.new()
    foe_box.add_theme_constant_override("separation", 4)
    _foe_panel.add_child(foe_box)
    var foe_row := HBoxContainer.new()
    foe_box.add_child(foe_row)
    _foe_name = _label("???", 22, UI.FF_TEXT)
    _foe_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    foe_row.add_child(_foe_name)
    _foe_level = _label("Nv. 1", 17, UI.GOLD)
    foe_row.add_child(_foe_level)
    _foe_bar = UI.hp_bar(UI.GREEN, 16, true)
    foe_box.add_child(_foe_bar)
    _foe_hp_text = _label("", 15, UI.FF_TEXT_DIM)
    _foe_hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    foe_box.add_child(_foe_hp_text)

    # Panneau héros haut-droite pour libérer la scène centrale
    _hero_panel = PanelContainer.new()
    _place(_hero_panel, 1.0, 0.0, 1.0, 0.0, -396.0, 22.0, -24.0, 132.0)
    add_child(_hero_panel)
    var hero_box := VBoxContainer.new()
    hero_box.add_theme_constant_override("separation", 4)
    _hero_panel.add_child(hero_box)
    _hero_name = _label("Kael  ·  Nv. 1", 20, UI.FF_TEXT)
    hero_box.add_child(_hero_name)
    _hero_bar = UI.hp_bar(UI.GREEN, 16, true)
    hero_box.add_child(_hero_bar)
    _hero_hp_text = _label("", 15, UI.FF_TEXT_DIM)
    _hero_hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    hero_box.add_child(_hero_hp_text)

    # Boîte de message bas-gauche
    var message_panel := PanelContainer.new()
    _place(message_panel, 0.0, 1.0, 1.0, 1.0, 24.0, -144.0, -492.0, -24.0)
    add_child(message_panel)
    _message = _label("", 20, UI.FF_TEXT)
    _message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    _message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    _message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    message_panel.add_child(_message)

    # Panneau d'actions FF bas-droite
    var commands := PanelContainer.new()
    _place(commands, 1.0, 1.0, 1.0, 1.0, -474.0, -144.0, -24.0, -24.0)
    add_child(commands)
    var command_box := VBoxContainer.new()
    command_box.alignment = BoxContainer.ALIGNMENT_CENTER
    command_box.add_theme_constant_override("separation", 2)
    commands.add_child(command_box)
    var center := CenterContainer.new()
    command_box.add_child(center)
    var row := HBoxContainer.new()
    row.add_theme_constant_override("separation", 10)
    center.add_child(row)
    _attack_button = _action_button("Attaque")
    _attack_button.pressed.connect(_on_attack)
    row.add_child(_attack_button)
    _heal_button = _action_button("Soin")
    _heal_button.pressed.connect(_on_heal)
    row.add_child(_heal_button)
    _flee_button = _action_button("Fuite")
    _flee_button.pressed.connect(_on_flee)
    row.add_child(_flee_button)
    if not _touch_device():
        var key_hint := _label("1 Attaque · 2 Soin · 3 Fuite", 12, UI.FF_TEXT_DIM)
        key_hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
        command_box.add_child(key_hint)


func _apply_assets() -> void:
    if _bg_rect != null:
        _bg_rect.texture = BG_TEXTURES.get(_biome, BG_TEXTURES["meadow"])
    if _foe_sprite != null and model != null:
        var tex: Texture2D = ENEMY_TEXTURES.get(model.foe_kind, ENEMY_TEXTURES["gobelin"])
        _foe_sprite.texture = tex
        _foe_sprite.modulate = Color.WHITE
        _foe_sprite.scale = Vector2(3.0, 3.0)
        _foe_sprite.visible = true
    if _hero_sprite != null:
        _hero_sprite.modulate = Color.WHITE
        _hero_sprite.scale = Vector2(3.0, 3.0)


func _place(control: Control, al: float, at: float, ar: float, ab: float, ol: float, ot: float, orr: float, ob: float) -> void:
    control.anchor_left = al
    control.anchor_top = at
    control.anchor_right = ar
    control.anchor_bottom = ab
    control.offset_left = ol
    control.offset_top = ot
    control.offset_right = orr
    control.offset_bottom = ob


func _label(text: String, font_size: int, color: Color) -> Label:
    var label := Label.new()
    label.text = text
    label.add_theme_font_size_override("font_size", font_size)
    label.add_theme_color_override("font_color", color)
    return label


func _action_button(text: String) -> Button:
    var button := Button.new()
    button.text = text
    button.custom_minimum_size = Vector2(134, 68)
    button.focus_mode = Control.FOCUS_NONE
    button.mouse_filter = Control.MOUSE_FILTER_STOP
    button.add_theme_font_size_override("font_size", 19)
    return button


func _touch_device() -> bool:
    return DisplayServer.is_touchscreen_available() or OS.has_feature("mobile") or OS.has_feature("android")


func _refresh(animate: bool = true) -> void:
    if model == null or _foe_name == null:
        return
    _foe_name.text = model.foe_name
    _foe_level.text = "Nv. %d" % (model.tier + 1)
    _foe_bar.max_value = model.foe_max_hp
    if animate and is_inside_tree():
        if _foe_bar_tween != null and _foe_bar_tween.is_valid():
            _foe_bar_tween.kill()
        _foe_bar_tween = create_tween()
        _foe_bar_tween.tween_property(_foe_bar, "value", float(model.foe_hp), 0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    else:
        _foe_bar.value = model.foe_hp
    _foe_hp_text.text = "%d / %d PV" % [model.foe_hp, model.foe_max_hp]
    UI.tint_hp(_foe_bar, float(model.foe_hp) / float(maxi(1, model.foe_max_hp)))

    _hero_name.text = "%s  ·  Nv. %d" % [model.hero_name, model.hero_level]
    _hero_bar.max_value = model.hero_max_hp
    if animate and is_inside_tree():
        if _hero_bar_tween != null and _hero_bar_tween.is_valid():
            _hero_bar_tween.kill()
        _hero_bar_tween = create_tween()
        _hero_bar_tween.tween_property(_hero_bar, "value", float(model.hero_hp), 0.25).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    else:
        _hero_bar.value = model.hero_hp
    _hero_hp_text.text = "%d / %d PV" % [model.hero_hp, model.hero_max_hp]
    UI.tint_hp(_hero_bar, float(model.hero_hp) / float(maxi(1, model.hero_max_hp)))
    if _heal_button != null:
        _heal_button.text = "Soin (%d)" % model.heals_left


func _set_message(text: String) -> void:
    if _message != null:
        _message.text = text


func _set_buttons(enabled: bool) -> void:
    if _attack_button == null:
        return
    _attack_button.disabled = not enabled
    var can_heal: bool = model != null and model.heals_left > 0 and model.hero_hp < model.hero_max_hp
    _heal_button.disabled = not enabled or not can_heal
    _flee_button.disabled = not enabled or not _allow_flee


func _on_attack() -> void:
    if busy or model == null:
        return
    busy = true
    _set_buttons(false)
    var result: Dictionary = model.player_attack()
    var dmg := int(result.damage)
    var is_crit := bool(result.crit)
    var text := "%s attaque ! -%d PV" % [model.hero_name, dmg]
    if is_crit:
        text += "  (coup critique !)"
    _set_message(text)
    _play_hero_attack_anim(dmg, is_crit)
    _refresh()
    await _wait(0.85)
    if not is_inside_tree():
        return
    if bool(result.dead):
        await _victory()
        return
    await _enemy_turn()


func _on_heal() -> void:
    if busy or model == null:
        return
    if model.heals_left <= 0:
        _set_message("Plus de soin disponible !")
        return
    if model.hero_hp >= model.hero_max_hp:
        _set_message("Les PV sont déjà au maximum.")
        return
    busy = true
    _set_buttons(false)
    var result: Dictionary = model.player_heal()
    var healed := int(result.healed)
    _set_message("%s se soigne : +%d PV" % [model.hero_name, healed])
    _play_hero_heal_anim(healed)
    _refresh()
    await _wait(0.7)
    if not is_inside_tree():
        return
    await _enemy_turn()


func _on_flee() -> void:
    if busy or model == null or not _allow_flee:
        return
    busy = true
    _set_buttons(false)
    var result: Dictionary = model.try_flee()
    if bool(result.ok):
        _set_message("%s s'échappe..." % model.hero_name)
        _hero_pose_override = 2
        var t := create_tween()
        t.tween_property(self, "_hero_anim_offset:x", 120.0, 0.35).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
        await _wait(0.55)
        if not is_inside_tree():
            return
        _finish({"won": false, "lost": false, "hp": model.hero_hp, "xp": 0})
        return
    _set_message("Impossible de fuir !")
    await _wait(0.6)
    if not is_inside_tree():
        return
    await _enemy_turn()


func _enemy_turn() -> void:
    var result: Dictionary = model.foe_attack()
    var dmg := int(result.damage)
    _set_message("%s riposte ! -%d PV" % [model.foe_name, dmg])
    _play_foe_attack_anim(dmg)
    _refresh()
    await _wait(0.85)
    if not is_inside_tree():
        return
    if bool(result.dead):
        await _defeat()
        return
    busy = false
    _set_buttons(true)
    _set_message("Que fait %s ?" % model.hero_name)


func _victory() -> void:
    _foe_dead = true
    _hero_pose_override = 7
    _set_message("%s est vaincu ! +%d XP" % [model.foe_name, model.xp_reward()])
    if _foe_sprite != null:
        var vt := create_tween()
        vt.set_parallel(true)
        vt.tween_property(_foe_sprite, "modulate:a", 0.0, 0.45)
        vt.tween_property(_foe_sprite, "scale", Vector2(2.4, 1.2), 0.45)
    await _wait(0.95)
    if not is_inside_tree():
        return
    _finish({"won": true, "lost": false, "hp": model.hero_hp, "xp": model.xp_reward()})


func _defeat() -> void:
    _hero_pose_override = 6
    _set_message("%s s'effondre... Retour au village." % model.hero_name)
    if _hero_sprite != null:
        var dt := create_tween()
        dt.tween_property(_hero_sprite, "modulate:a", 0.35, 0.4)
    await _wait(1.1)
    if not is_inside_tree():
        return
    _finish({"won": false, "lost": true, "hp": 0, "xp": 0})


func _finish(result: Dictionary) -> void:
    busy = true
    _set_buttons(false)
    if model != null:
        result["heals"] = model.heals_left
    finished.emit(result)


func _wait(seconds: float) -> void:
    await get_tree().create_timer(seconds).timeout


func _unhandled_input(event: InputEvent) -> void:
    if busy or model == null:
        return
    if event is InputEventKey and event.pressed and not event.echo:
        match event.keycode:
            KEY_1, KEY_A:
                _on_attack()
            KEY_2, KEY_S:
                _on_heal()
            KEY_3, KEY_F:
                _on_flee()


func _process(delta: float) -> void:
    _time += delta
    if _screen_shake > 0.0:
        _screen_shake = maxf(0.0, _screen_shake - delta * 3.8)
    _update_actors()


func _foe_base_pos() -> Vector2:
    var w := maxf(320.0, size.x)
    var h := maxf(240.0, size.y)
    return Vector2(w * 0.28, h * 0.50)


func _hero_base_pos() -> Vector2:
    var w := maxf(320.0, size.x)
    var h := maxf(240.0, size.y)
    return Vector2(w * 0.72, h * 0.53)


func _layout_stage() -> void:
    if _ambient_motes != null and size.x > 10.0:
        _ambient_motes.position = Vector2(size.x * 0.5, size.y * 0.38)
        _ambient_motes.emission_rect_extents = Vector2(size.x * 0.45, size.y * 0.28)
    _update_actors()


func _update_actors() -> void:
    if _hero_sprite == null or _foe_sprite == null:
        return
    var shake_vec := Vector2.ZERO
    if _screen_shake > 0.0:
        shake_vec = Vector2(sin(_time * 68.0) * 7.0 * _screen_shake, cos(_time * 54.0) * 3.5 * _screen_shake)

    var foe_idle_y := sin(_time * 2.6) * 3.5
    var foe_pos := _foe_base_pos() + _foe_anim_offset + shake_vec
    _foe_sprite.position = foe_pos + Vector2(0.0, foe_idle_y)
    _foe_shadow.position = _foe_base_pos() + Vector2(_foe_anim_offset.x, 68.0) + shake_vec
    var foe_sh := 1.0 - foe_idle_y * 0.015
    _foe_shadow.scale = Vector2(foe_sh, foe_sh)
    if _foe_frame_override >= 0:
        _foe_sprite.frame = _foe_frame_override
    else:
        _foe_sprite.frame = 0 if int(floor(_time * 2.4)) % 2 == 0 else 1

    var hero_idle_y := sin(_time * 2.6 + 1.2) * 2.2
    var hero_pos := _hero_base_pos() + _hero_anim_offset + shake_vec
    _hero_sprite.position = hero_pos + Vector2(0.0, hero_idle_y)
    _hero_shadow.position = _hero_base_pos() + Vector2(_hero_anim_offset.x, 62.0) + shake_vec
    var hero_sh := 1.0 - hero_idle_y * 0.015
    _hero_shadow.scale = Vector2(hero_sh, hero_sh)
    if _hero_pose_override >= 0:
        _hero_sprite.frame = _hero_pose_override
    else:
        _hero_sprite.frame = 0 if int(floor(_time * 2.2)) % 2 == 0 else 1


func _play_intro_anim() -> void:
    if DisplayServer.get_name() == "headless":
        return
    _hero_anim_offset = Vector2(90.0, 0.0)
    _foe_anim_offset = Vector2(-90.0, 0.0)
    var t := create_tween()
    t.set_parallel(true)
    t.tween_property(self, "_hero_anim_offset:x", 0.0, 0.24).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    t.tween_property(self, "_foe_anim_offset:x", 0.0, 0.24).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)


func _spawn_hit_burst(pos: Vector2, col: Color) -> void:
    if _hit_burst == null:
        return
    _hit_burst.position = pos
    _hit_burst.color = col
    _hit_burst.restart()
    _hit_burst.emitting = true


func _flash_bar(bar: ProgressBar, col: Color) -> void:
    if bar == null:
        return
    bar.modulate = col
    var bt := create_tween()
    bt.tween_property(bar, "modulate", Color.WHITE, 0.22)


func _play_hero_attack_anim(dmg: int, is_crit: bool) -> void:
    if DisplayServer.get_name() == "headless":
        return
    var t := create_tween()
    _hero_pose_override = 3
    t.tween_property(self, "_hero_anim_offset:x", -110.0, 0.14).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    t.tween_callback(func():
        _hero_pose_override = 4
        _foe_frame_override = 3
        _screen_shake = 1.0 if is_crit else 0.55
        _flash_sprite(_foe_sprite, Color(2.2, 2.0, 1.8, 1.0))
        _flash_bar(_foe_bar, Color(1.6, 1.1, 1.0, 1.0))
        _spawn_hit_burst(_foe_base_pos() + Vector2(0, -8), Color("#ffe45e") if is_crit else Color("#b8ecff"))
        _play_vfx(_foe_base_pos() + Vector2(0, -10), [3, 4] if is_crit else [0, 1, 2], 0.08)
        _spawn_floating_text(_foe_base_pos() + Vector2(0, -76), ("CRIT -%d" % dmg) if is_crit else ("-%d" % dmg), Color("#ffe45e") if is_crit else Color("#ff7066"))
        var knock := create_tween()
        knock.tween_property(self, "_foe_anim_offset:x", -16.0, 0.07)
        knock.tween_property(self, "_foe_anim_offset:x", 0.0, 0.16).set_trans(Tween.TRANS_SINE)
    )
    t.tween_interval(0.22)
    t.tween_callback(func():
        _hero_pose_override = 2
        if not _foe_dead:
            _foe_frame_override = -1
    )
    t.tween_property(self, "_hero_anim_offset:x", 0.0, 0.18).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)
    t.tween_callback(func():
        if not _foe_dead:
            _hero_pose_override = -1
    )


func _play_hero_heal_anim(healed: int) -> void:
    if DisplayServer.get_name() == "headless":
        return
    _hero_pose_override = 5
    _flash_bar(_hero_bar, Color(0.9, 1.6, 1.1, 1.0))
    _spawn_hit_burst(_hero_base_pos() + Vector2(0, -8), Color("#8cf7b2"))
    _play_vfx(_hero_base_pos() + Vector2(0, -8), [5, 6], 0.14)
    _spawn_floating_text(_hero_base_pos() + Vector2(0, -76), "+%d PV" % healed, Color("#7ef59b"))
    var t := create_tween()
    t.tween_interval(0.45)
    t.tween_callback(func(): _hero_pose_override = -1)


func _play_foe_attack_anim(dmg: int) -> void:
    if DisplayServer.get_name() == "headless":
        return
    var t := create_tween()
    _foe_frame_override = 2
    t.tween_property(self, "_foe_anim_offset:x", 105.0, 0.16).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    t.tween_callback(func():
        _hero_pose_override = 6
        _screen_shake = 0.65
        _flash_sprite(_hero_sprite, Color(2.0, 1.3, 1.3, 1.0))
        _flash_bar(_hero_bar, Color(1.6, 1.0, 1.0, 1.0))
        _spawn_hit_burst(_hero_base_pos() + Vector2(0, -6), Color("#ff6b6b"))
        _play_vfx(_hero_base_pos() + Vector2(0, -6), [7], 0.18)
        _spawn_floating_text(_hero_base_pos() + Vector2(0, -76), "-%d" % dmg, Color("#ff6b6b"))
        var knock := create_tween()
        knock.tween_property(self, "_hero_anim_offset:x", 14.0, 0.07)
        knock.tween_property(self, "_hero_anim_offset:x", 0.0, 0.16).set_trans(Tween.TRANS_SINE)
    )
    t.tween_interval(0.22)
    t.tween_callback(func():
        _foe_frame_override = -1
        _hero_pose_override = -1
    )
    t.tween_property(self, "_foe_anim_offset:x", 0.0, 0.18).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


func _play_vfx(pos: Vector2, frames: Array, frame_time: float) -> void:
    if _vfx_sprite == null:
        return
    _vfx_sprite.position = pos
    _vfx_sprite.visible = true
    var vt := create_tween()
    for f in frames:
        vt.tween_callback(func(): _vfx_sprite.frame = int(f))
        vt.tween_interval(frame_time)
    vt.tween_callback(func(): _vfx_sprite.visible = false)


func _flash_sprite(s: Sprite2D, flash_col: Color) -> void:
    if s == null:
        return
    s.modulate = flash_col
    var ft := create_tween()
    ft.tween_property(s, "modulate", Color.WHITE, 0.18)


func _spawn_floating_text(pos: Vector2, text: String, col: Color) -> void:
    var lbl := Label.new()
    lbl.text = text
    lbl.add_theme_font_size_override("font_size", 28)
    lbl.add_theme_color_override("font_color", col)
    lbl.add_theme_color_override("font_outline_color", Color("#120d1a"))
    lbl.add_theme_constant_override("outline_size", 6)
    lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    lbl.position = pos - Vector2(80, 20)
    lbl.custom_minimum_size = Vector2(160, 40)
    _stage.add_child(lbl)
    var ft := create_tween()
    ft.set_parallel(true)
    ft.tween_property(lbl, "position:y", lbl.position.y - 46.0, 0.65).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_OUT)
    ft.tween_property(lbl, "modulate:a", 0.0, 0.65).set_delay(0.15)
    ft.chain().tween_callback(lbl.queue_free)


func _ellipse_pts(rx: float, ry: float) -> PackedVector2Array:
    var pts := PackedVector2Array()
    for i in 20:
        var a := TAU * float(i) / 20.0
        pts.append(Vector2(cos(a) * rx, sin(a) * ry))
    return pts
