extends Control

# Écran de combat minimal : Attaque / Soin / Fuite, gros boutons tactiles.

signal finished(result: Dictionary)

const Model = preload("res://scripts/battle_model.gd")
const UI = preload("res://scripts/ui_theme.gd")

var model
var busy := false

var _built := false
var _time := 0.0
var _shake := 0.0
var _shake_who := 0
var _shake_tween: Tween
var _hit_impact := 0.0
var _hit_who := 0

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


func _ready() -> void:
    mouse_filter = Control.MOUSE_FILTER_STOP
    _build_ui()
    set_process(true)
    resized.connect(queue_redraw)
    if model != null:
        _refresh()


func setup(data: Dictionary) -> void:
    model = Model.new(data)
    _build_ui()
    _refresh()
    busy = false
    _set_buttons(true)
    _set_message("Un %s sauvage apparaît !" % model.foe_name)


func _build_ui() -> void:
    if _built:
        return
    _built = true
    theme = UI.build()

    _foe_panel = PanelContainer.new()
    _place(_foe_panel, 0.0, 0.0, 0.0, 0.0, 24.0, 24.0, 410.0, 128.0)
    add_child(_foe_panel)
    var foe_box := VBoxContainer.new()
    foe_box.add_theme_constant_override("separation", 4)
    _foe_panel.add_child(foe_box)
    var foe_row := HBoxContainer.new()
    foe_box.add_child(foe_row)
    _foe_name = _label("???", 22, UI.INK)
    _foe_name.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    foe_row.add_child(_foe_name)
    _foe_level = _label("Nv. 1", 17, UI.INK_SOFT)
    foe_row.add_child(_foe_level)
    _foe_bar = UI.hp_bar(UI.GREEN)
    foe_box.add_child(_foe_bar)
    _foe_hp_text = _label("", 15, UI.INK_SOFT)
    _foe_hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    foe_box.add_child(_foe_hp_text)

    _hero_panel = PanelContainer.new()
    _place(_hero_panel, 0.0, 1.0, 0.0, 1.0, 24.0, -276.0, 392.0, -170.0)
    add_child(_hero_panel)
    var hero_box := VBoxContainer.new()
    hero_box.add_theme_constant_override("separation", 4)
    _hero_panel.add_child(hero_box)
    _hero_name = _label("Kael  ·  Nv. 1", 20, UI.INK)
    hero_box.add_child(_hero_name)
    _hero_bar = UI.hp_bar(UI.GREEN)
    hero_box.add_child(_hero_bar)
    _hero_hp_text = _label("", 15, UI.INK_SOFT)
    _hero_hp_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
    hero_box.add_child(_hero_hp_text)

    var message_panel := PanelContainer.new()
    _place(message_panel, 0.0, 1.0, 1.0, 1.0, 24.0, -160.0, -476.0, -56.0)
    add_child(message_panel)
    _message = _label("", 20, UI.INK)
    _message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    _message.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    _message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    message_panel.add_child(_message)

    var commands := PanelContainer.new()
    _place(commands, 1.0, 1.0, 1.0, 1.0, -458.0, -160.0, -24.0, -56.0)
    add_child(commands)
    var center := CenterContainer.new()
    commands.add_child(center)
    var row := HBoxContainer.new()
    row.add_theme_constant_override("separation", 8)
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
    button.custom_minimum_size = Vector2(132, 62)
    button.focus_mode = Control.FOCUS_NONE
    button.mouse_filter = Control.MOUSE_FILTER_STOP
    button.add_theme_font_size_override("font_size", 19)
    return button


func _refresh() -> void:
    if model == null or _foe_name == null:
        return
    _foe_name.text = model.foe_name
    _foe_level.text = "Nv. %d" % (model.tier + 1)
    _foe_bar.max_value = model.foe_max_hp
    _foe_bar.value = model.foe_hp
    _foe_hp_text.text = "%d / %d PV" % [model.foe_hp, model.foe_max_hp]
    UI.tint_hp(_foe_bar, float(model.foe_hp) / float(maxi(1, model.foe_max_hp)))
    _hero_name.text = "%s  ·  Nv. %d" % [model.hero_name, model.hero_level]
    _hero_bar.max_value = model.hero_max_hp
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
    _heal_button.disabled = not enabled
    _flee_button.disabled = not enabled


func _on_attack() -> void:
    if busy or model == null:
        return
    busy = true
    _set_buttons(false)
    var result: Dictionary = model.player_attack()
    var text := "%s attaque ! -%d PV" % [model.hero_name, int(result.damage)]
    if bool(result.crit):
        text += "  (coup critique)"
    _set_message(text)
    _bump(1)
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
    _set_message("%s se soigne : +%d PV" % [model.hero_name, int(result.healed)])
    _refresh()
    await _wait(0.7)
    if not is_inside_tree():
        return
    await _enemy_turn()


func _on_flee() -> void:
    if busy or model == null:
        return
    busy = true
    _set_buttons(false)
    var result: Dictionary = model.try_flee()
    if bool(result.ok):
        _set_message("%s s'échappe..." % model.hero_name)
        await _wait(0.6)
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
    _set_message("%s riposte ! -%d PV" % [model.foe_name, int(result.damage)])
    _bump(2)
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
    _set_message("%s est vaincu ! +%d XP" % [model.foe_name, model.xp_reward()])
    await _wait(1.0)
    if not is_inside_tree():
        return
    _finish({"won": true, "lost": false, "hp": model.hero_hp, "xp": model.xp_reward()})


func _defeat() -> void:
    _set_message("%s s'effondre... Retour au village." % model.hero_name)
    await _wait(1.2)
    if not is_inside_tree():
        return
    _finish({"won": false, "lost": true, "hp": 0, "xp": 0})


func _finish(result: Dictionary) -> void:
    busy = true
    _set_buttons(false)
    finished.emit(result)


func _wait(seconds: float) -> void:
    await get_tree().create_timer(seconds).timeout


func _set_shake(value: float) -> void:
    _shake = value
    queue_redraw()


func _bump(who: int) -> void:
    _shake_who = who
    _hit_who = who
    _hit_impact = 1.0
    if _shake_tween != null and _shake_tween.is_valid():
        _shake_tween.kill()
    _shake_tween = create_tween()
    _shake_tween.tween_method(_set_shake, 1.0, 0.0, 0.35)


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
    if _hit_impact > 0.0:
        _hit_impact = maxf(0.0, _hit_impact - delta * 2.8)
    queue_redraw()


func _draw() -> void:
    var w := size.x
    var h := size.y
    if w <= 1.0 or h <= 1.0:
        return
    _draw_background(w, h)
    _draw_foe(_offset(1, _actor_pos(1, w, h)))
    _draw_hero(_offset(2, _actor_pos(2, w, h)))
    _draw_hit_effect(w, h)


func _actor_pos(which: int, w: float, h: float) -> Vector2:
    if which == 1:
        return Vector2(w * 0.72, h * 0.38 + sin(_time * 2.1) * 4.0)
    return Vector2(w * 0.26, h * 0.56 + sin(_time * 2.1 + 1.3) * 2.0)


func _offset(who: int, base: Vector2) -> Vector2:
    if _shake_who != who or _shake <= 0.0:
        return base
    return base + Vector2(sin((1.0 - _shake) * 50.0) * 9.0 * _shake, 0.0)


func _draw_background(w: float, h: float) -> void:
    var horizon := h * 0.60
    var bands := 14
    var top := Color("#7ec4ee")
    var mid := Color("#b8ddf5")
    var low := Color("#ffe8b8")
    for i in bands:
        var t := float(i) / float(bands - 1)
        var band_h := horizon / float(bands)
        var col := top.lerp(mid, clampf(t * 1.3, 0.0, 1.0))
        col = col.lerp(low, clampf((t - 0.45) * 1.8, 0.0, 1.0))
        draw_rect(Rect2(0.0, band_h * float(i), w, band_h + 1.0), col)

    # Soleil
    var sun_pos := Vector2(w * 0.82, h * 0.16)
    draw_circle(sun_pos, 58.0, Color(1.0, 0.93, 0.68, 0.18))
    draw_circle(sun_pos, 46.0, Color(1.0, 0.94, 0.72, 0.88))
    draw_circle(sun_pos, 38.0, Color(1.0, 0.97, 0.84, 0.95))

    # Nuages
    _draw_cloud(Vector2(fmod(w * 0.15 + _time * 8.0, w + 160.0) - 80.0, h * 0.12), 1.0, Color(1, 1, 1, 0.72))
    _draw_cloud(Vector2(fmod(w * 0.55 + _time * 5.5, w + 200.0) - 100.0, h * 0.2), 0.75, Color(1, 1, 1, 0.55))
    _draw_cloud(Vector2(fmod(w * 0.85 + _time * 6.5, w + 180.0) - 90.0, h * 0.09), 0.6, Color(1, 1, 1, 0.5))

    # Collines lointaines
    draw_colored_polygon(PackedVector2Array([
        Vector2(0, horizon), Vector2(0, horizon - 46), Vector2(w * 0.18, horizon - 104),
        Vector2(w * 0.36, horizon - 40), Vector2(w * 0.56, horizon - 96),
        Vector2(w * 0.78, horizon - 34), Vector2(w, horizon - 70), Vector2(w, horizon)
    ]), Color("#a9d0b8"))
    draw_colored_polygon(PackedVector2Array([
        Vector2(0, horizon), Vector2(0, horizon - 18), Vector2(w * 0.24, horizon - 58),
        Vector2(w * 0.48, horizon - 14), Vector2(w * 0.70, horizon - 44),
        Vector2(w, horizon - 12), Vector2(w, horizon)
    ]), Color("#94c3a0"))

    # Sol
    var ground_top := Color("#7dca64")
    var ground_bot := Color("#5da848")
    for i in 8:
        var t := float(i) / 7.0
        var gy := horizon + (h - horizon) * t
        var gh := (h - horizon) / 7.0 + 1.0
        draw_rect(Rect2(0, gy, w, gh), ground_top.lerp(ground_bot, t))
    draw_rect(Rect2(0, horizon, w, 8), Color("#98d87a"))

    # Ombres au sol
    for i in 7:
        var px := w * (0.08 + 0.14 * float(i))
        var py := horizon + 34.0 + float(i % 3) * 46.0
        draw_colored_polygon(_ellipse(Vector2(px, py), 58.0, 11.0), Color(0.32, 0.55, 0.28, 0.16))

    # Brins d'herbe au premier plan
    for i in 18:
        var gx := w * (float(i) / 17.0) + sin(float(i) * 1.7) * 18.0
        var gy := horizon + 18.0 + float(i % 5) * 28.0
        var sway := sin(_time * 2.0 + float(i) * 0.6) * 3.0
        var gc := Color(0.38, 0.62, 0.3, 0.55)
        draw_line(Vector2(gx, gy), Vector2(gx + sway - 2.0, gy - 12.0), gc, 2.0)
        draw_line(Vector2(gx + 4.0, gy), Vector2(gx + 4.0 + sway, gy - 9.0), gc, 1.8)


func _draw_cloud(center: Vector2, s: float, col: Color) -> void:
    draw_circle(center + Vector2(-22.0 * s, 2.0 * s), 16.0 * s, col)
    draw_circle(center + Vector2(0.0, -4.0 * s), 20.0 * s, col)
    draw_circle(center + Vector2(24.0 * s, 1.0 * s), 17.0 * s, col)
    draw_circle(center + Vector2(10.0 * s, 6.0 * s), 14.0 * s, col)


func _draw_foe(pos: Vector2) -> void:
    draw_colored_polygon(_ellipse(pos + Vector2(0, 48), 78.0, 18.0), Color(0.18, 0.3, 0.16, 0.3))
    var kind := "gobelin"
    if model != null:
        kind = model.foe_kind
    match kind:
        "loup":
            _draw_wolf(pos)
        "spectre":
            _draw_wraith(pos)
        _:
            _draw_goblin(pos)


func _draw_goblin(pos: Vector2) -> void:
    var body := Color("#5c9a45")
    var belly := Color("#a8cf72")
    draw_colored_polygon(PackedVector2Array([pos + Vector2(-26, -6), pos + Vector2(-52, -34), pos + Vector2(-34, 8)]), Color("#3f7a35"))
    draw_colored_polygon(PackedVector2Array([pos + Vector2(26, -6), pos + Vector2(52, -34), pos + Vector2(34, 8)]), Color("#3f7a35"))
    draw_colored_polygon(_ellipse(pos + Vector2(0, 18), 42.0, 36.0), body)
    draw_colored_polygon(_ellipse(pos + Vector2(0, 24), 24.0, 22.0), belly)
    draw_circle(pos + Vector2(-13, -2), 9.0, Color("#fff8e7"))
    draw_circle(pos + Vector2(13, -2), 9.0, Color("#fff8e7"))
    draw_circle(pos + Vector2(-12, -1), 4.2, Color("#2a1f18"))
    draw_circle(pos + Vector2(14, -1), 4.2, Color("#2a1f18"))
    draw_line(pos + Vector2(-19, -13), pos + Vector2(-7, -9), Color("#2f5a28"), 3.0)
    draw_line(pos + Vector2(19, -13), pos + Vector2(7, -9), Color("#2f5a28"), 3.0)
    draw_line(pos + Vector2(-8, 16), pos + Vector2(8, 16), Color("#2f5a28"), 3.0)


func _draw_wolf(pos: Vector2) -> void:
    var fur := Color("#9aa1ab")
    var dark := Color("#6d747e")
    draw_colored_polygon(PackedVector2Array([pos + Vector2(30, 8), pos + Vector2(66, -18), pos + Vector2(58, 22)]), dark)
    for i in 4:
        var lx := -26.0 + float(i) * 17.0
        draw_rect(Rect2(pos + Vector2(lx, 26), Vector2(9, 24)), dark)
    draw_colored_polygon(_ellipse(pos + Vector2(0, 16), 44.0, 26.0), fur)
    draw_colored_polygon(_ellipse(pos + Vector2(-26, -8), 24.0, 22.0), fur)
    draw_colored_polygon(PackedVector2Array([pos + Vector2(-38, -22), pos + Vector2(-44, -50), pos + Vector2(-22, -32)]), dark)
    draw_colored_polygon(PackedVector2Array([pos + Vector2(-16, -26), pos + Vector2(-8, -50), pos + Vector2(0, -26)]), dark)
    draw_colored_polygon(PackedVector2Array([pos + Vector2(-48, -6), pos + Vector2(-66, 2), pos + Vector2(-48, 10)]), dark)
    draw_circle(pos + Vector2(-33, -12), 4.2, Color("#ffd75e"))
    draw_circle(pos + Vector2(-19, -12), 4.2, Color("#ffd75e"))
    draw_circle(pos + Vector2(-33, -12), 1.8, Color("#2a1f18"))
    draw_circle(pos + Vector2(-19, -12), 1.8, Color("#2a1f18"))


func _draw_wraith(pos: Vector2) -> void:
    draw_circle(pos + Vector2(0, -6), 62.0, Color(0.55, 0.4, 0.95, 0.16))
    var cloak := Color("#7a5bb5")
    var dark := Color("#4a3470")
    draw_colored_polygon(_ellipse(pos + Vector2(0, 0), 40.0, 38.0), dark)
    draw_colored_polygon(_ellipse(pos + Vector2(0, -2), 34.0, 32.0), cloak)
    for i in 4:
        var bx := -27.0 + float(i) * 18.0
        draw_colored_polygon(PackedVector2Array([
            pos + Vector2(bx, 24), pos + Vector2(bx + 18, 24), pos + Vector2(bx + 9, 54)
        ]), dark)
    draw_circle(pos + Vector2(-12, -8), 7.0, Color("#c9f4ff"))
    draw_circle(pos + Vector2(12, -8), 7.0, Color("#c9f4ff"))
    draw_circle(pos + Vector2(-12, -8), 2.8, Color("#2b1f4a"))
    draw_circle(pos + Vector2(12, -8), 2.8, Color("#2b1f4a"))
    draw_line(pos + Vector2(-7, 12), pos + Vector2(7, 12), Color("#2b1f4a"), 2.5)


func _draw_hero(pos: Vector2) -> void:
    draw_colored_polygon(_ellipse(pos + Vector2(0, 38), 44.0, 12.0), Color(0.15, 0.22, 0.12, 0.3))
    # Fourreau dans le dos
    draw_line(pos + Vector2(-26, 26), pos + Vector2(30, -14), Color("#6b4426"), 8.0)
    draw_line(pos + Vector2(24, -9), pos + Vector2(32, -16), Color("#c9c3b8"), 5.0)
    # Jambes
    draw_rect(Rect2(pos + Vector2(-16, 6), Vector2(13, 26)), Color("#3b3547"))
    draw_rect(Rect2(pos + Vector2(3, 6), Vector2(13, 26)), Color("#3b3547"))
    draw_rect(Rect2(pos + Vector2(-17, 26), Vector2(15, 8)), Color("#4a3524"))
    draw_rect(Rect2(pos + Vector2(2, 26), Vector2(15, 8)), Color("#4a3524"))
    # Torse
    draw_rect(Rect2(pos + Vector2(-22, -22), Vector2(44, 32)), Color("#2c2018"))
    draw_rect(Rect2(pos + Vector2(-20, -20), Vector2(40, 28)), Color("#4f7fc0"))
    draw_rect(Rect2(pos + Vector2(-20, 2), Vector2(40, 6)), Color("#7a5232"))
    draw_rect(Rect2(pos + Vector2(-4, 2), Vector2(8, 6)), Color("#e8c65a"))
    # Sacoche
    draw_rect(Rect2(pos + Vector2(-32, -2), Vector2(14, 16)), Color("#8a5a33"))
    # Bras
    draw_rect(Rect2(pos + Vector2(-34, -16), Vector2(12, 24)), Color("#3a5f95"))
    draw_rect(Rect2(pos + Vector2(22, -16), Vector2(12, 24)), Color("#3a5f95"))
    draw_circle(pos + Vector2(-28, 9), 5.0, Color("#f2c49b"))
    draw_circle(pos + Vector2(28, 9), 5.0, Color("#f2c49b"))
    # Cou et tête (vue de dos)
    draw_rect(Rect2(pos + Vector2(-7, -30), Vector2(14, 12)), Color("#d9a97f"))
    draw_circle(pos + Vector2(0, -38), 17.0, Color("#2c2018"))
    draw_circle(pos + Vector2(0, -39), 15.0, Color("#f2c49b"))
    draw_circle(pos + Vector2(0, -41), 15.0, Color("#5b3a24"))
    draw_rect(Rect2(pos + Vector2(-15, -36), Vector2(30, 7)), Color("#5b3a24"))
    # Casquette
    draw_circle(pos + Vector2(0, -49), 14.0, Color("#ac3f3a"))
    draw_circle(pos + Vector2(0, -50), 12.0, Color("#d9574f"))
    draw_rect(Rect2(pos + Vector2(-14, -51), Vector2(28, 4)), Color("#ac3f3a"))
    draw_rect(Rect2(pos + Vector2(-4, -61), Vector2(8, 6)), Color("#ac3f3a"))


func _draw_hit_effect(w: float, h: float) -> void:
    if _hit_impact <= 0.0:
        return
    var pos := _actor_pos(_hit_who, w, h)
    var alpha := _hit_impact
    var col := Color(1.0, 0.95, 0.75, alpha * 0.9)
    var radius := 18.0 + (1.0 - alpha) * 34.0
    for i in 8:
        var a := TAU * float(i) / 8.0 + (1.0 - alpha) * 0.5
        var inner := radius * 0.45
        var outer := radius
        draw_line(pos + Vector2(cos(a), sin(a)) * inner, pos + Vector2(cos(a), sin(a)) * outer, col, 3.0 * alpha + 0.5)
    draw_circle(pos, radius * 0.25, Color(1.0, 1.0, 1.0, alpha * 0.35))


func _ellipse(center: Vector2, rx: float, ry: float) -> PackedVector2Array:
    var pts := PackedVector2Array()
    for i in 24:
        var a := TAU * float(i) / 24.0
        pts.append(center + Vector2(cos(a) * rx, sin(a) * ry))
    return pts
