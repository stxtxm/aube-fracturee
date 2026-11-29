extends Control

signal battle_closed(status: String)

const BattleModel = preload("res://scripts/battle_model.gd")
const UnitCard = preload("res://scripts/unit_card.gd")
const UiStyle = preload("res://scripts/ui_style.gd")
const REGULAR_FONT = preload("res://fonts/LiberationSerif-Regular.ttf")
const BOLD_FONT = preload("res://fonts/LiberationSerif-Bold.ttf")

var model
var portrait_cache := {}
var unit_cards := {}
var enemy_cards := {}
var hero_cards := {}

var enemy_row: HBoxContainer
var party_row: HBoxContainer
var turn_strip: HBoxContainer
var message_label: Label
var round_label: Label
var command_body: VBoxContainer
var command_panel: PanelContainer
var battlefield: Control
var fx_layer: Control

var intro_overlay: Control
var result_overlay: Control
var help_overlay: Control
var intro_button: Button
var result_button: Button
var help_close: Button
var help_button: Button
var sound_button: Button
var result_eyebrow: Label
var result_title: Label
var result_body: Label
var result_rewards: Label

var start_immediately := false
var return_to_map := false
var encounter_ids: Array = []

var busy := false
var menu_state := "waiting"
var pending_action := ""
var pending_skill := -1
var pending_item := -1

var muted := false
var sfx_streams := {}
var sfx_players: Array = []
var sfx_cursor := 0


func _ready() -> void:
    _build_theme()
    _build_background()
    _build_layout()
    _setup_audio()
    _setup_battle()
    _build_overlays()
    if start_immediately:
        intro_overlay.visible = false
        _begin_turn()
    else:
        _show_intro()


func _build_theme() -> void:
    var app_theme := Theme.new()
    app_theme.default_font = REGULAR_FONT
    app_theme.default_font_size = 16

    var normal := UiStyle.panel(Color(0.035, 0.045, 0.072, 0.9), UiStyle.BORDER, 8, 1)
    normal.content_margin_left = 14
    normal.content_margin_right = 14
    normal.content_margin_top = 8
    normal.content_margin_bottom = 8
    var hover := UiStyle.panel(Color(0.07, 0.085, 0.12, 0.96), UiStyle.GOLD, 8, 1)
    var pressed := UiStyle.panel(Color(0.11, 0.09, 0.06, 0.98), UiStyle.GOLD_BRIGHT, 8, 1)
    var disabled := UiStyle.panel(Color(0.03, 0.035, 0.05, 0.72), Color(0.25, 0.24, 0.2, 0.4), 8, 1)

    app_theme.set_stylebox("normal", "Button", normal)
    app_theme.set_stylebox("hover", "Button", hover)
    app_theme.set_stylebox("pressed", "Button", pressed)
    app_theme.set_stylebox("disabled", "Button", disabled)
    app_theme.set_stylebox("focus", "Button", UiStyle.focus_ring())
    app_theme.set_font("font", "Button", BOLD_FONT)
    app_theme.set_font_size("font_size", "Button", 15)
    app_theme.set_color("font_color", "Button", UiStyle.INK)
    app_theme.set_color("font_hover_color", "Button", UiStyle.GOLD_BRIGHT)
    app_theme.set_color("font_pressed_color", "Button", UiStyle.VOID)
    app_theme.set_color("font_focus_color", "Button", UiStyle.GOLD_BRIGHT)
    app_theme.set_color("font_disabled_color", "Button", UiStyle.DIM)
    app_theme.set_color("font_outline_color", "Button", Color(0.01, 0.01, 0.02, 0.9))
    app_theme.set_constant("outline_size", "Button", 3)

    var panel_style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.92), UiStyle.BORDER, 10, 1)
    app_theme.set_stylebox("panel", "PanelContainer", panel_style)
    theme = app_theme


func _build_background() -> void:
    var background := TextureRect.new()
    background.texture = load("res://art/bg_shrine.jpg")
    background.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    background.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
    background.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(background)
    background.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    background.resized.connect(func() -> void: background.pivot_offset = background.size * 0.5)
    background.pivot_offset = Vector2(640, 360)

    var zoom := create_tween().set_loops()
    zoom.set_trans(Tween.TRANS_SINE)
    zoom.set_ease(Tween.EASE_IN_OUT)
    zoom.tween_property(background, "scale", Vector2(1.045, 1.045), 22.0)
    zoom.tween_property(background, "scale", Vector2.ONE, 22.0)

    var shade := TextureRect.new()
    var gradient := Gradient.new()
    gradient.colors = PackedColorArray([
        Color(0.008, 0.012, 0.024, 0.92),
        Color(0.008, 0.012, 0.024, 0.12),
        Color(0.008, 0.012, 0.024, 0.86)
    ])
    gradient.offsets = PackedFloat32Array([0.0, 0.48, 1.0])
    var gradient_texture := GradientTexture2D.new()
    gradient_texture.gradient = gradient
    gradient_texture.fill_from = Vector2(0, 0)
    gradient_texture.fill_to = Vector2(0, 1)
    gradient_texture.width = 8
    gradient_texture.height = 256
    shade.texture = gradient_texture
    shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    shade.stretch_mode = TextureRect.STRETCH_SCALE
    shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(shade)
    shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var vignette_gradient := Gradient.new()
    vignette_gradient.colors = PackedColorArray([Color(0, 0, 0, 0), Color(0, 0, 0, 0.6)])
    vignette_gradient.offsets = PackedFloat32Array([0.42, 1.0])
    var vignette_texture := GradientTexture2D.new()
    vignette_texture.gradient = vignette_gradient
    vignette_texture.fill = GradientTexture2D.FILL_RADIAL
    vignette_texture.fill_from = Vector2(0.5, 0.5)
    vignette_texture.fill_to = Vector2(0.5, 1.0)
    vignette_texture.width = 256
    vignette_texture.height = 256
    var vignette := TextureRect.new()
    vignette.texture = vignette_texture
    vignette.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
    vignette.stretch_mode = TextureRect.STRETCH_SCALE
    vignette.mouse_filter = Control.MOUSE_FILTER_IGNORE
    add_child(vignette)
    vignette.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


func _build_layout() -> void:
    var margin := MarginContainer.new()
    add_child(margin)
    margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    margin.add_theme_constant_override("margin_left", 26)
    margin.add_theme_constant_override("margin_right", 26)
    margin.add_theme_constant_override("margin_top", 14)
    margin.add_theme_constant_override("margin_bottom", 14)

    var layout := VBoxContainer.new()
    layout.add_theme_constant_override("separation", 8)
    margin.add_child(layout)

    _build_header(layout)
    _build_turn_strip(layout)
    _build_battlefield(layout)
    _build_message(layout)
    _build_bottom(layout)

    fx_layer = Control.new()
    fx_layer.mouse_filter = Control.MOUSE_FILTER_IGNORE
    fx_layer.z_index = 5
    add_child(fx_layer)
    fx_layer.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)


func _build_header(layout: VBoxContainer) -> void:
    var header := HBoxContainer.new()
    header.custom_minimum_size = Vector2(0, 50)
    header.add_theme_constant_override("separation", 12)
    layout.add_child(header)

    var title_box := VBoxContainer.new()
    title_box.add_theme_constant_override("separation", 0)
    header.add_child(title_box)

    var title := _label("AUBE FRACTURÉE", 25, UiStyle.GOLD_BRIGHT)
    title.add_theme_font_override("font", BOLD_FONT)
    title.add_theme_color_override("font_outline_color", Color(0.01, 0.01, 0.02, 0.9))
    title.add_theme_constant_override("outline_size", 3)
    title_box.add_child(title)

    var subtitle := _label("LA CLAIRIÈRE DES MURMURES", 9, UiStyle.MUTED)
    title_box.add_child(subtitle)

    var spacer := Control.new()
    spacer.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    header.add_child(spacer)

    var round_panel := PanelContainer.new()
    round_panel.add_theme_stylebox_override(
        "panel", UiStyle.panel(Color(0.03, 0.04, 0.065, 0.8), UiStyle.BORDER_SOFT, 7, 1)
    )
    header.add_child(round_panel)
    round_label = _label("TOUR 1", 12, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER)
    round_label.custom_minimum_size = Vector2(88, 0)
    round_panel.add_child(round_label)

    help_button = _make_button("?", 13)
    help_button.custom_minimum_size = Vector2(38, 34)
    help_button.pressed.connect(_open_help)
    header.add_child(help_button)

    sound_button = _make_button("SON : OUI", 11)
    sound_button.custom_minimum_size = Vector2(104, 34)
    sound_button.pressed.connect(_toggle_sound)
    header.add_child(sound_button)


func _build_turn_strip(layout: VBoxContainer) -> void:
    var panel := PanelContainer.new()
    panel.custom_minimum_size = Vector2(0, 38)
    var style := UiStyle.panel(Color(0.03, 0.04, 0.06, 0.68), UiStyle.BORDER_SOFT, 8, 1)
    style.content_margin_left = 8
    style.content_margin_right = 8
    style.content_margin_top = 3
    style.content_margin_bottom = 3
    panel.add_theme_stylebox_override("panel", style)
    layout.add_child(panel)

    turn_strip = HBoxContainer.new()
    turn_strip.alignment = BoxContainer.ALIGNMENT_CENTER
    turn_strip.add_theme_constant_override("separation", 7)
    panel.add_child(turn_strip)


func _build_battlefield(layout: VBoxContainer) -> void:
    battlefield = Control.new()
    battlefield.custom_minimum_size = Vector2(0, 246)
    battlefield.size_flags_vertical = Control.SIZE_EXPAND_FILL
    battlefield.mouse_filter = Control.MOUSE_FILTER_IGNORE
    layout.add_child(battlefield)

    var center := CenterContainer.new()
    center.mouse_filter = Control.MOUSE_FILTER_IGNORE
    battlefield.add_child(center)
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    enemy_row = HBoxContainer.new()
    enemy_row.alignment = BoxContainer.ALIGNMENT_CENTER
    enemy_row.add_theme_constant_override("separation", 24)
    center.add_child(enemy_row)


func _build_message(layout: VBoxContainer) -> void:
    var panel := PanelContainer.new()
    panel.custom_minimum_size = Vector2(0, 40)
    var style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.8), UiStyle.GOLD, 7, 1)
    style.border_width_left = 3
    style.content_margin_left = 14
    style.content_margin_right = 14
    style.content_margin_top = 4
    style.content_margin_bottom = 4
    panel.add_theme_stylebox_override("panel", style)
    layout.add_child(panel)

    message_label = _label("La clairière retient son souffle.", 15, UiStyle.INK, HORIZONTAL_ALIGNMENT_CENTER)
    message_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    message_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    panel.add_child(message_label)


func _build_bottom(layout: VBoxContainer) -> void:
    var bottom := HBoxContainer.new()
    bottom.custom_minimum_size = Vector2(0, 216)
    bottom.add_theme_constant_override("separation", 14)
    layout.add_child(bottom)

    party_row = HBoxContainer.new()
    party_row.alignment = BoxContainer.ALIGNMENT_CENTER
    party_row.add_theme_constant_override("separation", 10)
    party_row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    bottom.add_child(party_row)

    command_panel = PanelContainer.new()
    command_panel.custom_minimum_size = Vector2(356, 0)
    var style := UiStyle.panel(Color(0.03, 0.04, 0.065, 0.94), UiStyle.BORDER, 10, 1)
    style.content_margin_left = 0
    style.content_margin_right = 0
    style.content_margin_top = 0
    style.content_margin_bottom = 0
    command_panel.add_theme_stylebox_override("panel", style)
    bottom.add_child(command_panel)

    var command_margin := MarginContainer.new()
    command_margin.add_theme_constant_override("margin_left", 12)
    command_margin.add_theme_constant_override("margin_right", 12)
    command_margin.add_theme_constant_override("margin_top", 10)
    command_margin.add_theme_constant_override("margin_bottom", 10)
    command_panel.add_child(command_margin)

    command_body = VBoxContainer.new()
    command_body.add_theme_constant_override("separation", 6)
    command_body.size_flags_vertical = Control.SIZE_EXPAND_FILL
    command_margin.add_child(command_body)


func _setup_audio() -> void:
    var names := ["ui_move", "ui_confirm", "hit", "crit", "magic", "heal", "guard", "victory", "defeat"]
    for sound_name in names:
        var stream = load("res://audio/%s.wav" % sound_name)
        if stream != null:
            sfx_streams[sound_name] = stream
    for i in 6:
        var player := AudioStreamPlayer.new()
        add_child(player)
        sfx_players.append(player)


func _play_sfx(id: String, pitch: float = 1.0, volume_db: float = -6.0) -> void:
    if muted or not sfx_streams.has(id) or sfx_players.is_empty():
        return
    var player: AudioStreamPlayer = sfx_players[sfx_cursor % sfx_players.size()]
    sfx_cursor += 1
    player.stop()
    player.stream = sfx_streams[id]
    player.pitch_scale = clamp(pitch, 0.5, 2.0)
    player.volume_db = volume_db
    player.play()


func _setup_battle() -> void:
    busy = false
    menu_state = "waiting"
    pending_action = ""
    pending_skill = -1
    pending_item = -1
    model = BattleModel.new(
        int(Time.get_unix_time_from_system()) % 2147483647, null, encounter_ids
    )

    for child in enemy_row.get_children():
        enemy_row.remove_child(child)
        child.queue_free()
    for child in party_row.get_children():
        party_row.remove_child(child)
        child.queue_free()
    enemy_cards.clear()
    hero_cards.clear()
    unit_cards.clear()

    for unit in model.party:
        var card = UnitCard.new()
        card.setup(unit, false)
        card.pressed.connect(_on_hero_card_pressed.bind(unit))
        card.focus_entered.connect(_play_sfx.bind("ui_move", 1.0, -18.0))
        party_row.add_child(card)
        hero_cards[unit] = card
        unit_cards[unit] = card

    for unit in model.enemies:
        var card = UnitCard.new()
        card.setup(unit, true)
        card.pressed.connect(_on_enemy_card_pressed.bind(unit))
        card.focus_entered.connect(_play_sfx.bind("ui_move", 1.0, -18.0))
        enemy_row.add_child(card)
        enemy_cards[unit] = card
        unit_cards[unit] = card

    _refresh_all()
    if model.enemies.size() == 1:
        _message("%s barre la route." % model.enemies[0].display_name)
    else:
        _message("%d gardiens corrompus barrent la route." % model.enemies.size())
    _show_waiting("La clairière retient son souffle.")


func _refresh_all() -> void:
    if model == null:
        return
    var active_actor = model.current()
    for unit in model.party:
        var card = hero_cards.get(unit)
        if card != null:
            card.refresh(unit == active_actor)
    for unit in model.enemies:
        var card = enemy_cards.get(unit)
        if card != null:
            card.refresh(unit == active_actor)
    round_label.text = "TOUR %d" % model.round_number
    _rebuild_turn_strip()


func _rebuild_turn_strip() -> void:
    for child in turn_strip.get_children():
        turn_strip.remove_child(child)
        child.queue_free()
    var active_actor = model.current()
    for unit in model.order:
        var active: bool = unit == active_actor
        var chip := PanelContainer.new()
        chip.mouse_filter = Control.MOUSE_FILTER_IGNORE
        var style := UiStyle.panel(
            Color(0.02, 0.03, 0.05, 0.88),
            UiStyle.GOLD if active else UiStyle.BORDER_SOFT,
            6,
            2 if active else 1
        )
        style.content_margin_left = 5
        style.content_margin_right = 8
        style.content_margin_top = 2
        style.content_margin_bottom = 2
        chip.add_theme_stylebox_override("panel", style)
        if not unit.is_alive():
            chip.modulate = Color(0.4, 0.4, 0.45, 0.6)

        var row := HBoxContainer.new()
        row.add_theme_constant_override("separation", 5)
        row.mouse_filter = Control.MOUSE_FILTER_IGNORE
        chip.add_child(row)

        var thumb := TextureRect.new()
        thumb.texture = _portrait(unit.portrait)
        thumb.custom_minimum_size = Vector2(18, 22)
        thumb.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
        thumb.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
        thumb.clip_contents = true
        thumb.mouse_filter = Control.MOUSE_FILTER_IGNORE
        row.add_child(thumb)

        var label := _label(
            unit.short_name, 10, UiStyle.GOLD_BRIGHT if active else UiStyle.MUTED
        )
        label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
        row.add_child(label)
        turn_strip.add_child(chip)


func _portrait(path: String) -> Texture2D:
    if not portrait_cache.has(path):
        portrait_cache[path] = load(path)
    return portrait_cache[path]


func _make_button(text: String, font_size: int = 15) -> Button:
    var button := Button.new()
    button.text = text
    button.custom_minimum_size = Vector2(0, 40)
    button.add_theme_font_override("font", BOLD_FONT)
    button.add_theme_font_size_override("font_size", font_size)
    button.focus_entered.connect(_play_sfx.bind("ui_move", 1.0, -18.0))
    button.mouse_entered.connect(_play_sfx.bind("ui_move", 1.0, -24.0))
    return button


func _label(
    text: String,
    size: int,
    color: Color,
    align: int = HORIZONTAL_ALIGNMENT_LEFT
) -> Label:
    var label := Label.new()
    label.text = text
    label.add_theme_font_size_override("font_size", size)
    label.add_theme_color_override("font_color", color)
    label.horizontal_alignment = align
    label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    return label


func _message(text: String) -> void:
    if message_label == null:
        return
    message_label.text = text
    message_label.modulate.a = 0.35
    var tween := create_tween()
    tween.tween_property(message_label, "modulate:a", 1.0, 0.18)


func _clear_command_body() -> void:
    for child in command_body.get_children():
        command_body.remove_child(child)
        child.queue_free()


func _show_waiting(text: String) -> void:
    menu_state = "waiting"
    _clear_command_body()
    var label := _label(text, 14, UiStyle.MUTED, HORIZONTAL_ALIGNMENT_CENTER)
    label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
    label.size_flags_vertical = Control.SIZE_EXPAND_FILL
    command_body.add_child(label)


func _show_commands() -> void:
    if model == null or not model.is_player_turn():
        return
    busy = false
    menu_state = "commands"
    pending_action = ""
    pending_skill = -1
    pending_item = -1
    _set_header_focus(true)
    _clear_command_body()

    var actor = model.current()
    var header := _label(
        "%s · %d/%d MP" % [actor.display_name, actor.mp, actor.max_mp],
        14,
        UiStyle.GOLD
    )
    header.add_theme_font_override("font", BOLD_FONT)
    command_body.add_child(header)

    var grid := GridContainer.new()
    grid.columns = 2
    grid.add_theme_constant_override("h_separation", 8)
    grid.add_theme_constant_override("v_separation", 6)
    command_body.add_child(grid)

    var attack := _command_button("1  Attaque")
    attack.pressed.connect(_on_attack_pressed)
    var skill := _command_button("2  Compétence")
    skill.pressed.connect(_show_skills)
    var item := _command_button("3  Objet")
    item.pressed.connect(_show_items)
    var defend := _command_button("4  Défense")
    defend.pressed.connect(_on_defend_pressed)
    var flee := _command_button("5  Fuite")
    flee.pressed.connect(_on_flee_pressed)
    for button in [attack, skill, item, defend, flee]:
        grid.add_child(button)

    attack.focus_neighbor_right = skill.get_path()
    skill.focus_neighbor_left = attack.get_path()
    attack.focus_neighbor_bottom = item.get_path()
    skill.focus_neighbor_bottom = defend.get_path()
    item.focus_neighbor_top = attack.get_path()
    defend.focus_neighbor_top = skill.get_path()
    item.focus_neighbor_right = defend.get_path()
    defend.focus_neighbor_left = item.get_path()
    item.focus_neighbor_bottom = flee.get_path()
    defend.focus_neighbor_bottom = flee.get_path()
    flee.focus_neighbor_top = item.get_path()

    var hint := _label("1–5 · Échap : aide · Manette : A / B", 9, UiStyle.DIM, HORIZONTAL_ALIGNMENT_CENTER)
    command_body.add_child(hint)
    attack.grab_focus()


func _command_button(text: String) -> Button:
    var button := _make_button(text, 14)
    button.custom_minimum_size = Vector2(0, 38)
    button.size_flags_horizontal = Control.SIZE_EXPAND_FILL
    return button


func _show_target_prompt(text: String) -> void:
    _clear_command_body()
    var header := _label(text, 15, UiStyle.GOLD_BRIGHT, HORIZONTAL_ALIGNMENT_CENTER)
    header.add_theme_font_override("font", BOLD_FONT)
    header.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    command_body.add_child(header)
    var hint := _label("Touche une carte. Échap pour revenir.", 10, UiStyle.MUTED, HORIZONTAL_ALIGNMENT_CENTER)
    hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    command_body.add_child(hint)
    var back := _make_button("RETOUR", 12)
    back.custom_minimum_size = Vector2(0, 36)
    back.pressed.connect(_cancel_menu)
    command_body.add_child(back)
    command_body.add_child(_label("", 4, Color.TRANSPARENT))


func _show_skills() -> void:
    if not _can_act():
        return
    menu_state = "skills"
    pending_action = "skill"
    _clear_command_body()
    var actor = model.current()
    var header := _label("Compétences — %s" % actor.display_name, 14, UiStyle.GOLD)
    header.add_theme_font_override("font", BOLD_FONT)
    command_body.add_child(header)

    var first_enabled: Button = null
    for i in actor.skills.size():
        var skill: Dictionary = actor.skills[i]
        var button := _make_button("%s  ·  %d MP" % [skill.name, int(skill.cost)], 13)
        button.custom_minimum_size = Vector2(0, 36)
        button.tooltip_text = "%s\n%s" % [skill.desc, _skill_target_label(str(skill.target))]
        button.disabled = actor.mp < int(skill.cost)
        button.pressed.connect(_on_skill_chosen.bind(i))
        command_body.add_child(button)
        if not button.disabled and first_enabled == null:
            first_enabled = button

    var back := _make_button("RETOUR", 12)
    back.custom_minimum_size = Vector2(0, 34)
    back.pressed.connect(_show_commands)
    command_body.add_child(back)
    if first_enabled != null:
        first_enabled.grab_focus()
    else:
        back.grab_focus()


func _skill_target_label(target: String) -> String:
    if target == "all_enemies":
        return "Cible : tous les gardiens"
    if target == "ally":
        return "Cible : un allié"
    return "Cible : un gardien"


func _show_items() -> void:
    if not _can_act():
        return
    menu_state = "items"
    pending_action = "item"
    _clear_command_body()
    var header := _label("Sac de voyage", 14, UiStyle.GOLD)
    header.add_theme_font_override("font", BOLD_FONT)
    command_body.add_child(header)

    var first_enabled: Button = null
    var added := false
    for i in model.inventory.size():
        var item: Dictionary = model.inventory[i]
        if int(item.count) <= 0:
            continue
        var button := _make_button("%s  ×%d" % [item.name, int(item.count)], 13)
        button.custom_minimum_size = Vector2(0, 36)
        button.tooltip_text = str(item.desc)
        button.pressed.connect(_on_item_chosen.bind(i))
        command_body.add_child(button)
        if first_enabled == null:
            first_enabled = button
        added = true

    if not added:
        command_body.add_child(_label("Le sac est vide.", 12, UiStyle.MUTED, HORIZONTAL_ALIGNMENT_CENTER))

    var back := _make_button("RETOUR", 12)
    back.custom_minimum_size = Vector2(0, 34)
    back.pressed.connect(_show_commands)
    command_body.add_child(back)
    if first_enabled != null:
        first_enabled.grab_focus()
    else:
        back.grab_focus()


func _on_attack_pressed() -> void:
    if not _can_act():
        return
    _play_sfx("ui_move", 1.1, -14)
    pending_action = "attack"
    menu_state = "target_enemy"
    _show_target_prompt("Choisis un gardien.")
    _set_targetable("enemy")
    _focus_first_target(model.alive_enemies())


func _on_skill_chosen(index: int) -> void:
    if not _can_act():
        return
    var actor = model.current()
    if index < 0 or index >= actor.skills.size():
        return
    var skill: Dictionary = actor.skills[index]
    if actor.mp < int(skill.cost):
        return
    pending_skill = index
    pending_action = "skill"
    if str(skill.target) == "all_enemies":
        _perform(func(): return model.player_skill(index, null))
        return

    _play_sfx("ui_move", 1.1, -14)
    if str(skill.target) == "ally":
        menu_state = "target_ally"
        _show_target_prompt("%s — choisis un allié." % skill.name)
        _set_targetable("ally")
        _focus_first_target(model.alive_party())
    else:
        menu_state = "target_enemy"
        _show_target_prompt("%s — choisis un gardien." % skill.name)
        _set_targetable("enemy")
        _focus_first_target(model.alive_enemies())


func _on_item_chosen(index: int) -> void:
    if not _can_act():
        return
    if index < 0 or index >= model.inventory.size():
        return
    var item: Dictionary = model.inventory[index]
    if int(item.count) <= 0:
        return
    pending_item = index
    pending_action = "item"
    menu_state = "target_ally"
    _play_sfx("ui_move", 1.1, -14)
    _show_target_prompt("%s — choisis un allié." % item.name)
    _set_targetable("ally")
    _focus_first_target(model.alive_party())


func _on_defend_pressed() -> void:
    if not _can_act():
        return
    _perform(func(): return model.player_defend())


func _on_flee_pressed() -> void:
    if not _can_act():
        return
    _perform(func(): return model.player_flee())


func _on_enemy_card_pressed(unit) -> void:
    if busy or model == null or not model.is_player_turn():
        return
    if menu_state != "target_enemy":
        return
    if pending_action == "attack":
        _perform(func(): return model.player_attack(unit))
    elif pending_action == "skill":
        var index := pending_skill
        _perform(func(): return model.player_skill(index, unit))


func _on_hero_card_pressed(unit) -> void:
    if busy or model == null or not model.is_player_turn():
        return
    if menu_state != "target_ally":
        return
    if pending_action == "skill":
        var index := pending_skill
        _perform(func(): return model.player_skill(index, unit))
    elif pending_action == "item":
        var index := pending_item
        _perform(func(): return model.player_item(index, unit))


func _perform(action: Callable) -> void:
    if busy or model == null:
        return
    busy = true
    _set_targetable("none")
    _show_waiting("Les dés roulent…")
    _play_sfx("ui_confirm", 1.05, -10)

    var result: Dictionary = action.call()
    if not bool(result.get("ok", false)):
        busy = false
        _message(str(result.get("text", "Action impossible.")))
        _show_commands()
        return

    await _animate_result(result)
    _refresh_all()
    if model.status != "playing":
        _show_result()
        return

    busy = false
    await get_tree().create_timer(0.2).timeout
    _begin_turn()


func _begin_turn() -> void:
    if model == null or model.status != "playing":
        return
    _refresh_all()
    var actor = model.current()
    if actor == null:
        return

    if actor.is_enemy:
        busy = true
        _set_targetable("none")
        _show_waiting("%s prépare son assaut…" % actor.display_name)
        _message("%s avance dans la brume." % actor.display_name)
        await get_tree().create_timer(0.55).timeout
        if model.status != "playing":
            _show_result()
            return
        var result: Dictionary = model.enemy_action()
        await _animate_result(result)
        _refresh_all()
        if model.status != "playing":
            _show_result()
            return
        busy = false
        await get_tree().create_timer(0.3).timeout
        _begin_turn()
    else:
        busy = false
        _message("À toi de jouer, %s." % actor.display_name)
        _show_commands()


func _animate_result(result: Dictionary) -> void:
    if result.has("text"):
        _message(str(result.text))
    var kind: String = str(result.get("kind", ""))
    var skill: Dictionary = result.get("skill", {})
    var aoe := not skill.is_empty() and str(skill.get("target", "")) == "all_enemies"
    var crit := false
    var card = null
    var hit_index := 0

    var actor_card = _card_for(result.get("actor"))
    if actor_card != null:
        _punch_card(actor_card)

    match kind:
        "damage":
            for hit in result.hits:
                card = _card_for(hit.target)
                if card == null:
                    continue
                _flash_card(card, Color(1.45, 0.55, 0.55))
                _shake_card(card)
                _popup(
                    card,
                    "-%d" % int(hit.amount),
                    UiStyle.GOLD_BRIGHT if bool(hit.crit) else UiStyle.RED,
                    34 if bool(hit.crit) else 28,
                    hit_index * 16
                )
                if bool(hit.crit):
                    crit = true
                hit_index += 1
            if crit:
                _play_sfx("crit")
                _screen_flash(Color(1.0, 0.78, 0.4, 0.16))
            elif aoe:
                _play_sfx("magic")
                _screen_flash(Color(0.5, 0.85, 1.0, 0.12))
            else:
                _play_sfx("hit")
            await get_tree().create_timer(0.7 if aoe else 0.5).timeout
        "heal":
            for hit in result.hits:
                card = _card_for(hit.target)
                if card == null:
                    continue
                _flash_card(card, Color(0.55, 1.35, 0.7))
                _popup(card, "+%d" % int(hit.amount), UiStyle.GREEN, 30)
            _play_sfx("heal")
            await get_tree().create_timer(0.55).timeout
        "mp":
            for hit in result.hits:
                card = _card_for(hit.target)
                if card == null:
                    continue
                _flash_card(card, Color(0.55, 0.8, 1.4))
                _popup(card, "+%d MP" % int(hit.amount), UiStyle.BLUE, 24)
            _play_sfx("heal", 1.25, -10)
            await get_tree().create_timer(0.5).timeout
        "defend":
            card = _card_for(result.get("actor"))
            if card != null:
                _popup(card, "GARDE", UiStyle.TEAL, 20)
                if int(result.get("mp_gain", 0)) > 0:
                    _popup(card, "+%d MP" % int(result.mp_gain), UiStyle.BLUE, 20, 26)
            _play_sfx("guard")
            await get_tree().create_timer(0.4).timeout
        "flee":
            _play_sfx("ui_confirm", 0.9, -6)
            await get_tree().create_timer(0.4).timeout
        "flee_fail":
            _play_sfx("guard", 0.8, -8)
            await get_tree().create_timer(0.4).timeout
        _:
            await get_tree().create_timer(0.2).timeout


func _flash_card(card: Control, color: Color) -> void:
    card.modulate = color
    var tween := create_tween()
    tween.tween_property(card, "modulate", Color.WHITE, 0.28)


func _shake_card(card: Control) -> void:
    card.pivot_offset = card.size * 0.5
    var tween := create_tween()
    tween.tween_property(card, "rotation", deg_to_rad(1.6), 0.05)
    tween.tween_property(card, "rotation", deg_to_rad(-1.2), 0.06)
    tween.tween_property(card, "rotation", 0.0, 0.07)


func _punch_card(card: Control) -> void:
    card.pivot_offset = card.size * 0.5
    var tween := create_tween()
    tween.tween_property(card, "scale", Vector2(1.025, 1.025), 0.08)
    tween.tween_property(card, "scale", Vector2.ONE, 0.16)


func _popup(
    card: Control,
    text: String,
    color: Color,
    font_size: int,
    extra_y: int = 0
) -> void:
    if card == null:
        return
    var label := Label.new()
    label.text = text
    label.add_theme_font_override("font", BOLD_FONT)
    label.add_theme_font_size_override("font_size", font_size)
    label.add_theme_color_override("font_color", color)
    label.add_theme_color_override("font_outline_color", Color(0.015, 0.015, 0.025, 1))
    label.add_theme_constant_override("outline_size", 5)
    label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
    label.custom_minimum_size = Vector2(160, 40)
    label.size = Vector2(160, 40)
    label.pivot_offset = Vector2(80, 20)
    label.mouse_filter = Control.MOUSE_FILTER_IGNORE
    fx_layer.add_child(label)

    var center := fx_layer.get_global_transform().affine_inverse() * card.get_global_rect().get_center()
    label.position = center - Vector2(80, 20 + extra_y)
    var tween := create_tween()
    tween.set_parallel(true)
    tween.tween_property(label, "position:y", label.position.y - 44, 0.85).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
    tween.tween_property(label, "modulate:a", 0.0, 0.45).set_delay(0.35)
    tween.chain().tween_callback(label.queue_free)


func _screen_flash(color: Color) -> void:
    var flash := ColorRect.new()
    flash.color = color
    flash.mouse_filter = Control.MOUSE_FILTER_IGNORE
    fx_layer.add_child(flash)
    flash.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    var tween := create_tween()
    tween.tween_property(flash, "color:a", 0.0, 0.32)
    tween.tween_callback(flash.queue_free)


func _card_for(unit):
    if unit == null:
        return null
    return unit_cards.get(unit)


func _set_targetable(mode: String) -> void:
    if model == null:
        return
    for unit in model.enemies:
        var card = enemy_cards.get(unit)
        if card != null:
            card.set_targetable(mode == "enemy")
    for unit in model.party:
        var card = hero_cards.get(unit)
        if card != null:
            card.set_targetable(mode == "ally")


func _focus_first_target(units: Array) -> void:
    for unit in units:
        if not unit.is_alive():
            continue
        var card = unit_cards.get(unit)
        if card != null:
            card.grab_focus()
            return


func _cancel_menu() -> void:
    if busy:
        return
    match menu_state:
        "target_enemy", "target_ally":
            _set_targetable("none")
            if pending_action == "skill":
                _show_skills()
            elif pending_action == "item":
                _show_items()
            else:
                _show_commands()
        "skills", "items":
            _show_commands()
        _:
            _open_help()


func _can_act() -> bool:
    if model == null or model.status != "playing" or busy or not model.is_player_turn():
        return false
    if _overlay_open():
        return false
    return true


func _overlay_open() -> bool:
    return (
        (intro_overlay != null and intro_overlay.visible)
        or (result_overlay != null and result_overlay.visible)
        or (help_overlay != null and help_overlay.visible)
    )


func _set_header_focus(enabled: bool) -> void:
    var mode := Control.FOCUS_ALL if enabled else Control.FOCUS_NONE
    if help_button != null:
        help_button.focus_mode = mode
        if not enabled and help_button.has_focus():
            help_button.release_focus()
    if sound_button != null:
        sound_button.focus_mode = mode
        if not enabled and sound_button.has_focus():
            sound_button.release_focus()


func _unhandled_input(event: InputEvent) -> void:
    if event.is_action_pressed("ui_cancel"):
        if help_overlay != null and help_overlay.visible:
            _close_help()
            get_viewport().set_input_as_handled()
            return
        if intro_overlay != null and intro_overlay.visible:
            return
        if result_overlay != null and result_overlay.visible:
            return
        if busy:
            return
        _cancel_menu()
        get_viewport().set_input_as_handled()
        return

    if event is InputEventKey and event.pressed and not event.echo:
        if result_overlay != null and result_overlay.visible and event.keycode == KEY_R:
            _on_replay_pressed()
            get_viewport().set_input_as_handled()
            return
        if event.keycode == KEY_F11:
            var window := get_window()
            window.mode = (
                Window.MODE_WINDOWED
                if window.mode == Window.MODE_FULLSCREEN
                else Window.MODE_FULLSCREEN
            )
            get_viewport().set_input_as_handled()
            return

        var side := -1
        match event.keycode:
            KEY_Z, KEY_W:
                side = SIDE_TOP
            KEY_S:
                side = SIDE_BOTTOM
            KEY_Q, KEY_A:
                side = SIDE_LEFT
            KEY_D:
                side = SIDE_RIGHT
        if side != -1:
            _move_focus(side)
            get_viewport().set_input_as_handled()
            return

        if not _can_act():
            return
        if menu_state == "commands":
            match event.keycode:
                KEY_1:
                    _on_attack_pressed()
                    get_viewport().set_input_as_handled()
                KEY_2:
                    _show_skills()
                    get_viewport().set_input_as_handled()
                KEY_3:
                    _show_items()
                    get_viewport().set_input_as_handled()
                KEY_4:
                    _on_defend_pressed()
                    get_viewport().set_input_as_handled()
                KEY_5:
                    _on_flee_pressed()
                    get_viewport().set_input_as_handled()


func _move_focus(side: int) -> void:
    var owner := get_viewport().gui_get_focus_owner()
    if owner == null:
        return
    var neighbor = owner.find_valid_focus_neighbor(side)
    if neighbor != null:
        neighbor.grab_focus()


func _toggle_sound() -> void:
    muted = not muted
    AudioServer.set_bus_mute(AudioServer.get_bus_index("Master"), muted)
    sound_button.text = "SON : NON" if muted else "SON : OUI"


func _new_overlay(z: int) -> Control:
    var overlay := Control.new()
    overlay.mouse_filter = Control.MOUSE_FILTER_STOP
    overlay.z_index = z
    overlay.visible = false
    add_child(overlay)
    overlay.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var dim := ColorRect.new()
    dim.color = Color(0.008, 0.01, 0.018, 0.72)
    dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
    overlay.add_child(dim)
    dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

    var center := CenterContainer.new()
    center.name = "Center"
    center.mouse_filter = Control.MOUSE_FILTER_IGNORE
    overlay.add_child(center)
    center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
    return overlay


func _overlay_column(center: Node, width: float) -> VBoxContainer:
    var panel := PanelContainer.new()
    panel.custom_minimum_size = Vector2(width, 0)
    var style := UiStyle.panel(Color(0.035, 0.045, 0.072, 0.97), UiStyle.GOLD, 14, 1)
    style.shadow_color = Color(0, 0, 0, 0.55)
    style.shadow_size = 24
    panel.add_theme_stylebox_override("panel", style)
    center.add_child(panel)

    var pad := MarginContainer.new()
    pad.add_theme_constant_override("margin_left", 30)
    pad.add_theme_constant_override("margin_right", 30)
    pad.add_theme_constant_override("margin_top", 24)
    pad.add_theme_constant_override("margin_bottom", 24)
    panel.add_child(pad)

    var column := VBoxContainer.new()
    column.add_theme_constant_override("separation", 9)
    pad.add_child(column)
    return column


func _build_overlays() -> void:
    _build_intro_overlay()
    _build_result_overlay()
    _build_help_overlay()


func _build_intro_overlay() -> void:
    intro_overlay = _new_overlay(20)
    var center = intro_overlay.get_node("Center")
    var column := _overlay_column(center, 680)

    column.add_child(_label("PROLOGUE", 10, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER))
    var title := _label("AUBE FRACTURÉE", 46, UiStyle.INK, HORIZONTAL_ALIGNMENT_CENTER)
    title.add_theme_font_override("font", BOLD_FONT)
    title.add_theme_color_override("font_outline_color", Color(0.01, 0.01, 0.02, 0.9))
    title.add_theme_constant_override("outline_size", 4)
    column.add_child(title)
    column.add_child(_label("—", 13, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER))

    var story := _label(
        "Le cristal d'aube s'est brisé. Des gardiens corrompus barrent la route du sanctuaire.\n"
        + "Kael n'a qu'une nuit pour les vaincre.",
        15,
        UiStyle.MUTED,
        HORIZONTAL_ALIGNMENT_CENTER
    )
    story.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    story.custom_minimum_size = Vector2(600, 0)
    column.add_child(story)

    var portraits := HBoxContainer.new()
    portraits.alignment = BoxContainer.ALIGNMENT_CENTER
    portraits.add_theme_constant_override("separation", 26)
    column.add_child(portraits)
    for unit in model.party:
        var item := VBoxContainer.new()
        item.alignment = BoxContainer.ALIGNMENT_CENTER
        item.add_theme_constant_override("separation", 3)
        portraits.add_child(item)

        var frame := PanelContainer.new()
        frame.custom_minimum_size = Vector2(98, 126)
        var frame_style := UiStyle.panel(Color(0.02, 0.03, 0.05, 0.9), UiStyle.BORDER, 8, 1)
        frame_style.content_margin_left = 3
        frame_style.content_margin_right = 3
        frame_style.content_margin_top = 3
        frame_style.content_margin_bottom = 3
        frame.add_theme_stylebox_override("panel", frame_style)
        item.add_child(frame)

        var texture := TextureRect.new()
        texture.texture = _portrait(unit.portrait)
        texture.custom_minimum_size = Vector2(92, 120)
        texture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
        texture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
        texture.clip_contents = true
        frame.add_child(texture)
        item.add_child(_label(unit.display_name, 12, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER))

    intro_button = _make_button("ENGAGER LE COMBAT", 14)
    intro_button.custom_minimum_size = Vector2(280, 50)
    intro_button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    intro_button.pressed.connect(_on_intro_pressed)
    column.add_child(intro_button)
    column.add_child(
        _label(
            "Souris / tactile  ·  Flèches ou ZQSD/WASD  ·  Manette",
            9,
            UiStyle.DIM,
            HORIZONTAL_ALIGNMENT_CENTER
        )
    )


func _build_result_overlay() -> void:
    result_overlay = _new_overlay(21)
    var center = result_overlay.get_node("Center")
    var column := _overlay_column(center, 620)

    result_eyebrow = _label("", 10, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER)
    column.add_child(result_eyebrow)
    result_title = _label("VICTOIRE", 42, UiStyle.GOLD_BRIGHT, HORIZONTAL_ALIGNMENT_CENTER)
    result_title.add_theme_font_override("font", BOLD_FONT)
    result_title.add_theme_color_override("font_outline_color", Color(0.01, 0.01, 0.02, 0.9))
    result_title.add_theme_constant_override("outline_size", 4)
    column.add_child(result_title)
    column.add_child(_label("—", 12, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER))

    result_body = _label("", 15, UiStyle.MUTED, HORIZONTAL_ALIGNMENT_CENTER)
    result_body.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    result_body.custom_minimum_size = Vector2(540, 0)
    column.add_child(result_body)

    result_rewards = _label("", 17, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER)
    column.add_child(result_rewards)

    result_button = _make_button("REJOUER LE COMBAT", 14)
    result_button.custom_minimum_size = Vector2(280, 50)
    result_button.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    result_button.pressed.connect(_on_replay_pressed)
    column.add_child(result_button)
    column.add_child(_label("R / Entrée pour relancer", 9, UiStyle.DIM, HORIZONTAL_ALIGNMENT_CENTER))


func _build_help_overlay() -> void:
    help_overlay = _new_overlay(22)
    var center = help_overlay.get_node("Center")
    var column := _overlay_column(center, 700)

    column.add_child(_label("COMMANDES", 26, UiStyle.GOLD_BRIGHT, HORIZONTAL_ALIGNMENT_CENTER))
    column.add_child(_label("—", 11, UiStyle.GOLD, HORIZONTAL_ALIGNMENT_CENTER))

    var grid := GridContainer.new()
    grid.columns = 2
    grid.add_theme_constant_override("h_separation", 24)
    grid.add_theme_constant_override("v_separation", 12)
    column.add_child(grid)

    _help_row(grid, "Souris / tactile", "Toucher les cartes et les boutons.")
    _help_row(grid, "Clavier", "Flèches / ZQSD / WASD · Entrée valider · Échap revenir · 1–5 actions.")
    _help_row(grid, "Manette", "Croix / stick · A valider · B revenir.")
    _help_row(grid, "Astuce", "Défense réduit les dégâts de moitié et rend 5 MP.")

    help_close = _make_button("FERMER", 13)
    help_close.custom_minimum_size = Vector2(220, 44)
    help_close.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
    help_close.pressed.connect(_close_help)
    column.add_child(help_close)
    column.add_child(_label("Échap / B pour fermer", 9, UiStyle.DIM, HORIZONTAL_ALIGNMENT_CENTER))


func _help_row(grid: GridContainer, title: String, body: String) -> void:
    var heading := _label(title, 13, UiStyle.GOLD)
    heading.add_theme_font_override("font", BOLD_FONT)
    heading.custom_minimum_size = Vector2(150, 0)
    grid.add_child(heading)
    var text := _label(body, 13, UiStyle.MUTED)
    text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
    text.custom_minimum_size = Vector2(460, 0)
    grid.add_child(text)


func _show_intro() -> void:
    intro_overlay.visible = true
    intro_overlay.modulate = Color(1, 1, 1, 0)
    var tween := create_tween()
    tween.tween_property(intro_overlay, "modulate:a", 1.0, 0.35)
    _set_header_focus(false)
    intro_button.grab_focus()


func _on_intro_pressed() -> void:
    if intro_overlay == null or not intro_overlay.visible:
        return
    _play_sfx("ui_confirm")
    intro_overlay.visible = false
    _set_header_focus(true)
    _begin_turn()


func _on_replay_pressed() -> void:
    _play_sfx("ui_confirm")
    result_overlay.visible = false
    if return_to_map:
        battle_closed.emit(model.status)
        return
    _set_header_focus(true)
    _setup_battle()
    _begin_turn()


func _show_result() -> void:
    if result_overlay.visible:
        return
    busy = false
    _set_targetable("none")
    _show_waiting("Le combat est terminé.")
    _set_header_focus(false)

    var won: bool = model.status == "victory"
    var fled: bool = model.status == "fled"
    if won:
        result_eyebrow.text = "PROLOGUE ACHEVÉ"
        result_title.text = "VICTOIRE"
        result_title.add_theme_color_override("font_color", UiStyle.GOLD_BRIGHT)
        result_body.text = "Les gardiens se dissipent. Le chemin du sanctuaire s'ouvre dans la lumière pâle."
        result_rewards.text = "+%d XP     ·     +%d pièces d'or" % [model.xp_reward, model.gold_reward]
        result_rewards.visible = true
        _play_sfx("victory")
    elif fled:
        result_eyebrow.text = "RETRAITE"
        result_title.text = "LA BRUME VOUS AVALE"
        result_title.add_theme_color_override("font_color", UiStyle.TEAL)
        result_body.text = "Kael recule hors de la clairière. Le sanctuaire attendra une autre nuit."
        result_rewards.visible = false
        _play_sfx("defeat", 1.15, -10)
    else:
        result_eyebrow.text = "DÉFAITE"
        result_title.text = "LA CLAIRIÈRE SE REFERME"
        result_title.add_theme_color_override("font_color", UiStyle.RED)
        result_body.text = "Les murmures emportent les noms des héros. Une autre aube se lèvera."
        result_rewards.visible = false
        _play_sfx("defeat")

    result_button.text = "REVENIR À LA CARTE" if return_to_map else "REJOUER LE COMBAT"
    result_overlay.visible = true
    result_overlay.modulate = Color(1, 1, 1, 0)
    var tween := create_tween()
    tween.tween_property(result_overlay, "modulate:a", 1.0, 0.3)
    result_button.grab_focus()


func _open_help() -> void:
    if busy or model == null or model.status != "playing":
        return
    if help_overlay == null or help_overlay.visible:
        return
    if intro_overlay.visible or result_overlay.visible:
        return
    if menu_state != "commands":
        return
    _play_sfx("ui_confirm", 1.1, -12)
    _disable_focus(command_body)
    _set_header_focus(false)
    help_overlay.visible = true
    help_overlay.modulate = Color(1, 1, 1, 0)
    var tween := create_tween()
    tween.tween_property(help_overlay, "modulate:a", 1.0, 0.15)
    help_close.grab_focus()


func _close_help() -> void:
    if help_overlay == null or not help_overlay.visible:
        return
    help_overlay.visible = false
    _set_header_focus(true)
    if _can_act():
        _show_commands()


func _disable_focus(node: Node) -> void:
    if node is Control:
        node.focus_mode = Control.FOCUS_NONE
    for child in node.get_children():
        _disable_focus(child)
